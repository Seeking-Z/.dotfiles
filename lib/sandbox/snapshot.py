"""Export the current working tree and separately cache trusted plugin code."""
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / ".config/sandbox"
HOME = Path.home()
CACHE = HOME / ".cache/dotfiles-sandbox"
DENIED = re.compile(
    r"(^|/)(\.git|\.ssh|\.gnupg|\.aws|\.codex|\.env|id_rsa|id_ed25519|\.netrc|"
    r"\.npmrc|\.kube|\.docker|\.config/gcloud)|credential|secret|password|token|"
    r"history|cached_layouts|private[_-]?key|\.(pem|key|pfx|p12|kdbx|gpg|age|log|bak)$", re.I)
SECRET = re.compile(
    rb"-----BEGIN [^\n]*PRIVATE KEY|(?:gh[pousr]_|github_pat_|sk-|AKIA)[\w-]{12,}|"
    rb"(?i:(?:token|api[_-]?key|secret|password|passwd|authorization|proxy|ssh_auth_sock)"
    rb'''["']?\s*[:=]\s*\S|bearer\s+[\w.-]{8,}|://[^/\s]+:[^/\s]+@|'''
    rb"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b)")


def git(repo, *args, data=None):
    return subprocess.check_output(["/usr/bin/git", "-C", repo, *args], input=data,
                                   env={"PATH": "/usr/bin", "HOME": str(HOME)}, timeout=30)


def regular(root, path):
    """Do not follow even an intermediate link. Read and check the same inode."""
    fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts:
            if part in (".", "..", "/"):
                return
            child = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 2**21:
            return
        with open(fd, "rb", closefd=False) as f:
            data = f.read(2**21 + 1)
        if len(data) <= 2**21 and b"\0" not in data and not SECRET.search(re.sub(
                rb'(?m)^(?:AllowInputMethodForPassword=False|ShowPreeditForPassword=False|'
                rb'\s*# Password : Your password .*|[ \t]*(?:export )?TMUX_POWERLINE_\w+="")[ \t]*$', b"", data)):
            return data, info.st_mode & 0o700
    except (FileNotFoundError, NotADirectoryError, PermissionError):
        return
    except OSError as exc:
        import errno
        if exc.errno not in (errno.ELOOP, errno.ENXIO):
            raise
    finally:
        os.close(fd)


def export(dest, repo=ROOT, allow=CONFIG / "dotfiles.allow"):
    paths = allow.read_text().splitlines()
    raw = git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *paths)
    ignored = set(git(repo, "ls-files", "-z", "-ci", "--exclude-standard").split(b"\0"))
    for name in set(raw.split(b"\0")) - ignored:
        path = Path(os.fsdecode(name))
        if not name or DENIED.search(str(path)) or not any(path.is_relative_to(p) for p in paths):
            continue
        result = regular(repo, path)
        if result:
            data, mode = result
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(mode)


def tools(tree):
    """Only known package code. No Mason registries, state, logs or host symlinks."""
    base = Path(".local/share/nvim/mason")
    binaries = tree / base / "bin"
    binaries.mkdir(parents=True)
    for name in ("bash-language-server", "lua-language-server", "prettier", "stylua",
                 "vscode-css-language-server", "vscode-json-language-server"):
        entry = HOME / base / "bin" / name
        if not entry.exists():
            continue
        target = entry.resolve(strict=True)
        relative = target.relative_to(HOME / base / "packages")
        package = relative.parts[0]
        if package not in {"bash-language-server", "lua-language-server", "css-lsp",
                           "json-lsp", "prettier", "stylua"}:
            raise ValueError("工具包路径无效")
        src = HOME / base / "packages" / package
        for file in src.rglob("*"):
            if file.is_symlink() or not file.is_file():
                continue
            path = file.relative_to(src)
            if any(part.startswith(".") for part in path.parts):
                continue
            if file != target and file.name != "lua-language-server" and (
                    file.suffix not in {".js", ".mjs", ".cjs", ".lua", ".json", ".wasm", ".so"}
                    or file.name.startswith("mason-") or file.name.endswith("history.json")):
                continue
            out = tree / file.relative_to(HOME)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(file, out)
        (binaries / name).symlink_to(Path("../packages") / relative)


def sync():
    # Export committed code, never working copies, reflogs, plugin caches or remotes.
    repos = [".oh-my-zsh", *(".tmux/plugins/" + name for name in
             ("tpm", "tmux-powerline", "vim-tmux-navigator"))]
    for name in json.loads((ROOT / ".config/nvim/lazy-lock.json").read_text()):
        if not re.fullmatch(r"[\w.-]+", name) or name in (".", ".."):
            raise ValueError("插件名无效")
        repos.append(".local/share/nvim/lazy/" + name)
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as work:
        tree = Path(work) / "plugins"
        for repo in repos:
            src = HOME / repo
            if src.is_symlink() or not (src / ".git").is_dir():
                raise ValueError(f"缺少可信插件仓库 {repo}")
            with tarfile.open(fileobj=io.BytesIO(git(src, "archive", "HEAD"))) as archive:
                archive.extractall(tree / repo, members=(m for m in archive if m.isfile()
                                   and (m.name.endswith(".lua") or not DENIED.search(m.name))), filter="data")
        site = HOME / ".local/share/nvim/site/parser"
        (tree / site.relative_to(HOME)).mkdir(parents=True, exist_ok=True)
        for parser in site.glob("*.so"):
            if parser.is_file() and not parser.is_symlink():
                out = tree / parser.relative_to(HOME)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(parser, out)
        queries = tree / ".local/share/nvim/site/queries"
        queries.symlink_to("../lazy/nvim-treesitter/runtime/queries")
        tools(tree)
        current = CACHE / "plugins"
        if current.exists():
            current.rename(Path(work) / "previous")
        try:
            tree.rename(current)
        except OSError:
            if (Path(work) / "previous").exists():
                (Path(work) / "previous").rename(current)
            raise


def prepare(work, label):
    if not (CACHE / "plugins/.oh-my-zsh/oh-my-zsh.sh").is_file():
        raise ValueError("请先运行 sandbox --sync-deps 同步本地插件")
    dots = work / ".dotfiles"
    export(dots)
    for path in (".zshrc", ".tmux.conf", ".config/nvim/init.lua"):
        if not (dots / path).is_file():
            raise ValueError(f"配置缺失或未通过敏感信息筛选 {path}")
    # Keep the original snapshot intact. Adapt separate startup files for offline use.
    zsh = (dots / ".zshrc").read_text()
    zsh = zsh[zsh.index('export ZSH='):].replace("mode auto", "mode disabled")
    # Replace only Agnoster's user@host segment in this instance's startup file.
    context = shlex.quote(label.replace("%", "%%"))
    zsh += f'''
if (( $+functions[prompt_segment] && $+functions[prompt_context] )); then
    prompt_context() {{
        prompt_segment "$AGNOSTER_CONTEXT_BG" "$AGNOSTER_CONTEXT_FG" {context}
    }}
else
    PROMPT={context}' '"$PROMPT"
fi
'''
    (work / ".zshrc").write_text(zsh)
    tmux = (dots / ".tmux.conf").read_text()
    (work / ".tmux.conf").write_text("".join(line for line in tmux.splitlines(True)
                                            if "tmux-plugins/" not in line))
    shutil.copytree(dots / ".config", work / ".config")
    nvim = work / ".config/nvim"
    init = (nvim / "init.lua").read_text()
    init = init[:init.index("if not vim.loop.fs_stat")] + init[init.index("vim.opt.rtp:prepend"):]
    (nvim / "init.lua").write_text(init.replace("spec = {", "install = {missing = false}, spec = {"))
    (nvim / "lua/plugins/mason-lspconfig.lua").write_text(
        'return { "mason-org/mason-lspconfig.nvim", enabled = false }\n')
