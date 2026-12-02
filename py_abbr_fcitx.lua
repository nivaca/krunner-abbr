-- SPDX-License-Identifier: GPL-3.0-or-later
-- Copyright (C) 2026 Nicolas Vaughan
--
-- Complemento de fcitx5 (fcitx5-lua): las abreviaturas de py-abbr en la Frase rápida.
-- py-abbr lo instala en ~/.local/share/fcitx5/lua/pyabbr/main.lua cuando
-- quick_phrase = true. Mientras se escribe en la Frase rápida, le pregunta a la ventana
-- de py-abbr (D-Bus, con busctl) qué ofrecer; al elegir algo que hay que correr
-- (órdenes, preguntas), no escribe nada y le pide a py-abbr que lo corra y lo pegue.

local fcitx = require("fcitx")

local SERVICE = "io.github.nivaca.AbbrApp"
local CALL = "busctl --user --timeout=0.3 --json=short call " .. SERVICE ..
             " /app " .. SERVICE .. " "
local MARK = "\u{2063}"  -- invisible: lo que va entre dos de estos no se escribe

-- an argument for sh, between single quotes
local function quote(s)
    return "'" .. s:gsub("'", "'\\''") .. "'"
end

-- the string of busctl's JSON answer ({"type":"s","data":["…"]}), decoded
local function json_string(out)
    -- (busctl lo da sin espacios; con ellos también vale)
    local _, last = out:find('"data"%s*:%s*%[%s*"')
    if not last then
        return nil
    end
    local i = last + 1
    local parts = {}
    local escapes = {['"'] = '"', ["\\"] = "\\", ["/"] = "/", b = "\b", f = "\f",
                     n = "\n", r = "\r", t = "\t"}
    while i <= #out do
        local c = out:sub(i, i)
        if c == '"' then
            return table.concat(parts)
        elseif c == "\\" then
            local e = out:sub(i + 1, i + 1)
            if e == "u" then
                local code = tonumber(out:sub(i + 2, i + 5), 16)
                i = i + 6
                -- un par sustituto: dos \u seguidos forman un carácter
                if code and code >= 0xD800 and code <= 0xDBFF
                        and out:sub(i, i + 1) == "\\u" then
                    local low = tonumber(out:sub(i + 2, i + 5), 16)
                    code = 0x10000 + (code - 0xD800) * 0x400 + (low - 0xDC00)
                    i = i + 6
                end
                parts[#parts + 1] = utf8.char(code or 0xFFFD)
            else
                parts[#parts + 1] = escapes[e] or e
                i = i + 2
            end
        else
            parts[#parts + 1] = c
            i = i + 1
        end
    end
    return nil
end

-- Quick Phrase asks at every key: the entries py-abbr offers for what was typed
function pyabbr_phrases(input)
    if input == nil or input == "" then
        return nil
    end
    local pipe = io.popen(CALL .. "QuickPhrase s " .. quote(input) .. " 2>/dev/null")
    if not pipe then
        return nil
    end
    local answer = json_string(pipe:read("a") or "")
    pipe:close()
    if not answer or answer == "" then
        return nil  -- py-abbr no corre, o nada coincide
    end
    local entries = {}
    for entry in (answer .. "\30"):gmatch("(.-)\30") do
        local commit, shown = entry:match("^(.-)\31(.*)$")
        if commit then
            entries[#entries + 1] = {commit, shown, fcitx.QuickPhraseAction.Commit}
        end
    end
    return entries
end

-- every text before it is written: py-abbr's mark is run by py-abbr, not written
function pyabbr_convert(text)
    if text:sub(1, #MARK) ~= MARK then
        return text  -- lo de siempre: rápido, sin tocarlo
    end
    local token = text:match("^" .. MARK .. "py%-abbr:(%d+)" .. MARK .. "$")
    if not token then
        return text
    end
    -- en segundo plano: el diálogo de py-abbr puede tardar, y fcitx5 no espera
    os.execute(CALL .. "QuickPhraseRun s " .. token .. " >/dev/null 2>&1 &")
    return ""
end

fcitx.addQuickPhraseHandler("pyabbr_phrases")
fcitx.addConverter("pyabbr_convert")
