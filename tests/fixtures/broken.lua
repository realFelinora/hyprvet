-- a config with mistakes on purpose
local mainMod = "SUPER"
local dsp = hl.dsp

hl.config({
    general = {
        gaps_in = 5,
        col = { active_border = { colors = {"rgba(ff00ffee)"}, angle = 45 } },
    },
    decoration = {
        blur = { sise = 3 },
        rounding = 10,
    },
    misc = { vfr = true },
    ["debug.fifo_pending_workaround"] = true,
    input = 3,
})

hl.bind(mainMod .. " + Q", hl.dsp.exec_cmd("kitty"), { repeating = true, mouse = true, lockd = true })
hl.bind(mainMod .. " + V", hl.dsp.window.toggle_float())
hl.bind(mainMod .. " + F", dsp.window.fullscren())
hl.bind(mainMod .. " + W", hl.dsp.exec_cmd("hyprctl dispatch workspace 3"))
hl.bind(mainMod .. " + E", hl.dsp.exec_cmd("hyprctl dispatch 'hl.dsp.focus({ workspace = 2 })'"))

hl.on("window.opened", function(w) end)
print(hl.get_config("general.gap_in"))
local s = [[ hl.dsp.nothing_here() inside a long string is fine ]]
--[[ hl.dsp.also_fine() in a comment ]]
hl.window_rule({ match = { class = "kitty" }, opacity = 0.9 })
