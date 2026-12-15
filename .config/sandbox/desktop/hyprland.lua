-- The display layer has no application launcher and no host desktop autostart.
dofile("/appearance.lua")
hl.config({
    misc = { disable_hyprland_logo = true, disable_splash_rendering = true, background_color = "rgb(1e1e2e)" },
    cursor = { no_hardware_cursors = true },
    xwayland = { enabled = true },
})
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })

-- The sandbox reads fixed requests. No Hyprland control socket crosses the boundary.
local function request(action)
    local stream = assert(io.open(os.getenv("XDG_RUNTIME_DIR") .. "/events", "a"))
    stream:write(action .. "\n")
    stream:close()
end
hl.bind("ALT + RETURN", function() request("terminal") end)
hl.bind("ALT + SPACE", function() request("menu") end)
hl.bind("ALT + E", function() request("files") end)
hl.bind("ALT + Q", hl.dsp.window.close())
hl.bind("ALT + BACKSPACE", hl.dsp.exit())
hl.bind("ALT + V", hl.dsp.window.float({ action = "toggle" }))
hl.bind("ALT + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.bind("ALT + mouse:273", hl.dsp.window.resize(), { mouse = true })
for key, direction in pairs({ H = "left", J = "down", K = "up", L = "right" }) do
    hl.bind("ALT + " .. key, hl.dsp.focus({ direction = direction }))
    hl.bind("ALT + SHIFT + " .. key, hl.dsp.window.swap({ direction = direction }))
end
for i = 1, 10 do
    hl.bind("ALT + " .. i % 10, hl.dsp.focus({ workspace = i }))
    hl.bind("ALT + SHIFT + " .. i % 10, hl.dsp.window.move({ workspace = i }))
end

hl.on("hyprland.start", function()
    if os.getenv("SANDBOX_CHECK") == "1" then
        hl.dispatch(hl.dsp.focus({ workspace = 2 }))
        if hl.get_active_workspace().id == 2 then request("workspace-ok") end
        hl.on("window.open", function(win)
            if win.class == "kitty" then request("kitty-ok") end
        end)
    end
    request("ready")
end)
