package.path = (debug.getinfo(1, "S").source:match("^@(.*/)") or "./") .. "?.lua;" .. package.path
local common = require("nc-common")

-- nc-extract-text.lua
-- Emit each source heading and each figure/table caption as one normalised
-- plain-text line on stderr. Used by build-html.sh --check to assert the HTML
-- preview contains all source content (the Phase-1 "content must not disappear"
-- gate). Writing to /dev/null as native; the useful output is the stderr lines.
local stringify = pandoc.utils.stringify

local function emit_text(s)
    s = s:gsub("%s+", " "):gsub("^%s+", ""):gsub("%s+$", "")
    if s ~= "" then io.stderr:write(s .. "\n") end
end

-- Drop a leading obsolete "N." so the emitted text matches the rendered (un-
-- numbered) heading; keep everything else verbatim.
return { { Pandoc = function(doc)
    doc:walk({
        Header = function(h) emit_text(common.heading_text(h, true)) end,
        Figure = function(f)
            if f.caption and f.caption.long then emit_text(stringify(f.caption.long)) end
        end,
        Table = function(t)
            if t.caption and t.caption.long then emit_text(stringify(t.caption.long)) end
        end,
        CodeBlock = function(cb)
            -- attributed mermaid caption= carries the figure explanation
            local a = cb.attributes
            if a and a.caption and a.caption ~= "" then emit_text(a.caption) end
        end,
    })
    return doc
end } }
