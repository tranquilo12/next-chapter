-- navigation.lua — the chapter navigation strip (opt-in).
--
-- With front matter `navigation: chapters`, every page header lists all
-- top-level sections ("chapters") and marks the one that the page belongs to
-- (see "Chapter navigation strip" in pdf-header.tex). Each chapter's name in the
-- strip comes from the heading's `nav="…"` attribute, or else from its text.
--
-- This filter runs LAST (defaults/next-chapter.yaml), after the table filter has
-- placed headings next to their tables, so it sees each heading where it will
-- print. A heading that a landscape table has pulled onto its rotated page is
-- already raw LaTeX by then, so it gets no strip entry; give such a chapter a
-- short introduction before its table.

local stringify = pandoc.utils.stringify

local function tex_escape(s)
    local map = {
        ["\\"] = "\\textbackslash{}", ["{"] = "\\{", ["}"] = "\\}",
        ["$"] = "\\$", ["&"] = "\\&", ["#"] = "\\#", ["%"] = "\\%",
        ["_"] = "\\_", ["^"] = "\\textasciicircum{}", ["~"] = "\\textasciitilde{}",
    }
    return (s:gsub("[\\{}%$&#%%_%^~]", function(c) return map[c] end))
end

local function enabled(meta)
    if not meta.navigation then return false end
    return stringify(meta.navigation):lower():gsub("%s", "") == "chapters"
end

function Pandoc(doc)
    if FORMAT ~= "latex" or not enabled(doc.meta) then
        return nil
    end
    -- The chapter level is the shallowest heading level in the body (level 1
    -- after the build's heading shift).
    local top = nil
    for _, b in ipairs(doc.blocks) do
        if b.t == "Header" and (top == nil or b.level < top) then top = b.level end
    end
    if top == nil then return nil end

    local names, out = {}, {}
    for _, b in ipairs(doc.blocks) do
        out[#out + 1] = b
        if b.t == "Header" and b.level == top and not b.classes:includes("unnumbered") then
            names[#names + 1] = b.attributes.nav or stringify(b.content)
            -- The label sits right after the heading, so it lands on the page
            -- where the heading prints.
            out[#out + 1] = pandoc.RawBlock("latex", "\\ncnavmark{" .. #names .. "}")
        end
    end
    if #names == 0 then return nil end

    local setup = { "\\ncnavtrue" }
    for _, name in ipairs(names) do
        setup[#setup + 1] = "\\ncnavadd{" .. tex_escape(name) .. "}"
    end
    setup[#setup + 1] = "\\ncnavapply"
    table.insert(out, 1, pandoc.RawBlock("latex", table.concat(setup, "\n")))
    doc.blocks = out
    return doc
end
