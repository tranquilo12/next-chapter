-- nc-extract-text.lua
-- Emit each source heading and each figure/table caption as one normalised
-- plain-text line on stderr. Used by build-html.sh --check to assert the HTML
-- preview contains all source content (the Phase-1 "content must not disappear"
-- gate). Writing to /dev/null as native; the useful output is the stderr lines.
local stringify = pandoc.utils.stringify

local function emit(s)
    s = s:gsub("%s+", " "):gsub("^%s+", ""):gsub("%s+$", "")
    if s ~= "" then io.stderr:write(s .. "\n") end
end

-- Drop a leading obsolete "N." so the emitted text matches the rendered (un-
-- numbered) heading; keep everything else verbatim.
local function heading_text(h)
    local ins = {}
    for _, x in ipairs(h.content) do ins[#ins + 1] = x end
    if ins[1] and ins[1].t == "Str" and ins[1].text:match("^%d+%.$") then
        table.remove(ins, 1)
        if ins[1] and ins[1].t == "Space" then table.remove(ins, 1) end
    end
    return stringify(ins)
end

function Pandoc(doc)
    doc:walk({
        Header = function(h) emit(heading_text(h)) end,
        Figure = function(f)
            if f.caption and f.caption.long then emit(stringify(f.caption.long)) end
        end,
        Table = function(t)
            if t.caption and t.caption.long then emit(stringify(t.caption.long)) end
        end,
        CodeBlock = function(cb)
            -- attributed mermaid caption= carries the figure explanation
            local a = cb.attributes
            if a and a.caption and a.caption ~= "" then emit(a.caption) end
        end,
    })
    return doc
end
