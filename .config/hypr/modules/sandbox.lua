-- Only a compositor registered by the launcher can take the keyboard submap.
local runtime = os.getenv("XDG_RUNTIME_DIR")
local escaped = nil
local function read(path)
    local file = io.open(path, "r")
    if not file then return end
    local value = file:read("*l")
    file:close()
    return value
end

local function verified(win)
    if not runtime or not win or win.pid <= 0 then return false end
    local registered = read(runtime .. "/dotfiles-sandbox/window-" .. win.pid)
    if not registered then return false end
    local stat = read("/proc/" .. win.pid .. "/stat")
    local process = stat and stat:match("^%d+ %(([^)]+)%) ")
    if process ~= "weston" and process ~= "Hyprland" then return false end
    local index = 0
    for field in stat:gmatch("%S+") do
        index = index + 1
        if index == 22 then return field == registered end
    end
    return false
end

local function focus()
    local win = hl.get_active_window()
    if not win or win.address ~= escaped then escaped = nil end
    local current = hl.get_current_submap()
    if not escaped and verified(win) then
        if current == "" or current == "reset" then
            hl.dispatch(hl.dsp.submap("sandbox"))
        end
    elseif current == "sandbox" then
        hl.dispatch(hl.dsp.submap("reset"))
    end
end

hl.define_submap("sandbox", function()
    hl.bind("CTRL + SHIFT + ESCAPE", function()
        local win = hl.get_active_window()
        escaped = win and win.address
        hl.dispatch(hl.dsp.submap("reset"))
    end)
end)
hl.on("window.active", focus)
-- Registration can follow the initial focus event. Recover after abrupt exit as well.
-- Hyprland's offline verifier crashes when tearing down an active Lua timer.
if os.getenv("DOTFILES_VERIFY_HYPRLAND") ~= "1" then
    hl.timer(focus, { timeout = 250, type = "repeat" })
end
