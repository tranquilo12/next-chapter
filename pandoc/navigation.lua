package.path = (debug.getinfo(1, "S").source:match("^@(.*/)") or "./") .. "?.lua;" .. package.path
local common = require("nc-common")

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

local tex_escape = common.escape

local function enabled(meta)
    if not meta.navigation then return false end
    return stringify(meta.navigation):lower():gsub("%s", "") == "chapters"
end

local function ledger_navigation(doc)
    local stages = doc.meta["nc-stages"] or {}
    local indexes = doc.meta["nc-indexes"] or {}
    local additions = {}
    local stage_ids = {}
    for i, stage in ipairs(stages) do
        local id, name = stringify(stage.id), stringify(stage.name)
        stage_ids[id] = i
        additions[id] = "\\ncstage{" .. i .. "}{" .. #stages .. "}{" .. tex_escape(name)
            .. "}{}{}"
    end
    for id, figures in pairs(indexes) do
        local entries = {}
        for _, figure in ipairs(figures) do
            local target = stringify(figure)
            local letter = target:match("^fig%-component%-(%a)$")
            local label = letter and ("Component " .. letter:upper()) or target:gsub("^fig%-", ""):gsub("%-", " ")
            entries[#entries + 1] = "\\ncindexentry{" .. tex_escape(target) .. "}{" .. tex_escape(label) .. "}"
        end
        additions[id] = (additions[id] or "") .. "\\noindent " .. table.concat(entries, "") .. "\\par"
    end
    local out, active = {}, nil
    for _, block in ipairs(doc.blocks) do
        local start = block.t == "Header" and stage_ids[block.identifier] or nil
        if not start and block.t == "RawBlock" and block.format == "latex" then
            for id, number in pairs(stage_ids) do
                if block.text:find("\\label{" .. id .. "}", 1, true) then start = number; break end
            end
        end
        if start then
            if active and start == active + 1 then
                local next_stage = stages[start]
                out[#out + 1] = pandoc.RawBlock("latex", "\\ncnextstage{"
                    .. tex_escape(stringify(next_stage.id)) .. "}{"
                    .. tex_escape(stringify(next_stage.name)) .. "}")
            end
            active = start
        end
        if block.t == "RawBlock" and block.format == "latex" then
            for id, code in pairs(additions) do
                local pos = block.text:find("\\label{" .. id .. "}", 1, true)
                if pos then
                    local start = block.text:find("\\section{", pos, true)
                    if start then
                        local i, depth = start + #"\\section{", 1
                        while i <= #block.text and depth > 0 do
                            local c = block.text:sub(i, i)
                            if c == "{" then depth = depth + 1 elseif c == "}" then depth = depth - 1 end
                            i = i + 1
                        end
                        if depth == 0 then block.text = block.text:sub(1, i - 1) .. "\n" .. code .. "\n" .. block.text:sub(i) end
                    else
                        local finish = pos + #("\\label{" .. id .. "}") - 1
                        block.text = block.text:sub(1, finish) .. "\n" .. code .. "\n" .. block.text:sub(finish + 1)
                    end
                end
            end
        end
        out[#out + 1] = block
        if block.t == "Header" and additions[block.identifier] then
            out[#out + 1] = pandoc.RawBlock("latex", additions[block.identifier])
        end
    end
    doc.blocks = out
    return doc
end

return { { Pandoc = function(doc)
    if FORMAT ~= "latex" then
        return nil
    end
    local selected = os.getenv("NC_PALETTE")
    if not selected or selected == "" then selected = stringify(doc.meta.palette or "") end
    if selected:lower():gsub("%s", "") == "ledger-leaf" then doc = ledger_navigation(doc) end
    if not enabled(doc.meta) then return doc end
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
end } }
