-- story-style.lua
-- Consistent styling for the repeating Epic/Story structure and callouts.
--   * strips redundant manual "N." numbering from top-level section titles
--     (LaTeX supplies the identical sequential number as a chip)
--   * turns **Tasks** / **Acceptance criteria** into styled sub-labels
--   * renders each **Gate** + shell block as a labelled code box
--   * renders ::: {.callout title="..."} fenced divs as panels
if FORMAT ~= "latex" then
    return {}
end

local stringify = pandoc.utils.stringify

local STORY_LABELS = {
    ["Tasks"] = true,
    ["Acceptance criteria"] = true,
}

local LANE_COLORS = {
    commercial = "laneCommercial",
    regulatory = "laneRegulatory",
    execution = "laneExecution",
    logistics = "laneLogistics",
    asset = "laneAsset",
    procurement = "laneProcurement",
    evidence = "laneEvidence",
}

-- Track whether we've emitted the first top-level section yet, so we can start
-- every *subsequent* numbered section on a fresh page (hard boundaries, no
-- bleed) without leaving a blank page before the very first one.
local seen_section = false

-- A "## N. Title" section: level-2 header whose first token is "digits."
local function is_numbered_section(h)
    if h.level ~= 2 then return false end
    local ins = h.content
    return ins[1] and ins[1].t == "Str" and ins[1].text:match("^%d+%.$") ~= nil
end

-- Is the block a diagram fence (asset-diagram or mermaid)? A section led
-- directly by one gets its own page from the diagram's landscape/needspace
-- machinery, so we neither add a \clearpage (would risk a blank page) nor a
-- toc-desc block (would break the heading-travels-with-figure adjacency in
-- mermaid-to-pdf.lua); that filter emits the desc for pulled headings instead.
local function is_diagram_block(b)
    if not b or b.t ~= "CodeBlock" then return false end
    for _, c in ipairs(b.classes) do
        if c == "asset-diagram" or c == "mermaid" then return true end
    end
    return false
end

local function tex_escape(s)
    local map = {
        ["\\"] = "\\textbackslash{}", ["{"] = "\\{", ["}"] = "\\}",
        ["$"] = "\\$", ["&"] = "\\&", ["#"] = "\\#", ["%"] = "\\%",
        ["_"] = "\\_", ["^"] = "\\textasciicircum{}", ["~"] = "\\textasciitilde{}",
    }
    return (s:gsub("[\\{}%$&#%%_%^~]", function(c) return map[c] end))
end

-- Para/Plain that is exactly one Strong span -> its text, else nil
local function bold_only_label(block)
    if not (block.t == "Para" or block.t == "Plain") then
        return nil
    end
    local inlines = block.content
    if #inlines ~= 1 or inlines[1].t ~= "Strong" then
        return nil
    end
    return stringify(inlines[1])
end

local function story_label(text)
    return pandoc.RawBlock("latex", "\\storylabel{" .. text .. "}")
end

local function gate_box(code_text)
    local lines = {}
    for line in (code_text .. "\n"):gmatch("(.-)\n") do
        lines[#lines + 1] = tex_escape(line)
    end
    while #lines > 0 and lines[#lines] == "" do lines[#lines] = nil end
    local body = table.concat(lines, " \\\\\n")
    return pandoc.RawBlock("latex",
        "\\begin{gatebox}\\ttfamily\\small\\setlength{\\parindent}{0pt}\n"
        .. body .. "\n\\end{gatebox}")
end

-- Strip a leading "N." Str (+ following Space) from section titles.
-- Only the top-level "N. Title" sections start with a "digits." token, so a
-- pattern match is sufficient and does not depend on heading level (pandoc
-- applies --shift-heading-level-by *after* Lua filters run).
local function strip_manual_number(header)
    local ins = header.content
    if #ins >= 1 and ins[1].t == "Str" and ins[1].text:match("^%d+%.$") then
        local start = 2
        if ins[2] and ins[2].t == "Space" then start = 3 end
        local kept = {}
        for k = start, #ins do kept[#kept + 1] = ins[k] end
        header.content = kept
    end
    return header
end

-- Process a flat list of blocks: labels, gate merge, callouts, header strip.
local function process(blocks)
    local out = {}
    local i = 1
    while i <= #blocks do
        local b = blocks[i]

        if b.t == "HorizontalRule" then
            -- redundant now that sections are strongly delineated
            i = i + 1

        elseif b.t == "Header" and is_numbered_section(b) then
            local part = b.attributes and b.attributes.part
            local desc = b.attributes and b.attributes.desc
            local diagram_led = is_diagram_block(blocks[i + 1])
            if part and part ~= "" then
                out[#out + 1] = pandoc.RawBlock("latex",
                    "\\addtocontents{toc}{\\protect\\nctocpart{" .. tex_escape(part) .. "}}")
            end
            if seen_section and not diagram_led then
                out[#out + 1] = pandoc.RawBlock("latex", "\\clearpage")
            end
            out[#out + 1] = strip_manual_number(b)
            if desc and desc ~= "" and not diagram_led then
                out[#out + 1] = pandoc.RawBlock("latex",
                    "\\addtocontents{toc}{\\protect\\nctocdescline{" .. tex_escape(desc) .. "}}")
            end
            seen_section = true
            i = i + 1

        elseif b.t == "Header" then
            out[#out + 1] = strip_manual_number(b)
            i = i + 1

        elseif b.t == "Div" and b.classes:includes("callout") then
            local title = b.attributes.title or "At a glance"
            out[#out + 1] = pandoc.RawBlock("latex",
                "\\begin{calloutbox}[" .. title .. "]")
            for _, inner in ipairs(process(b.content)) do
                out[#out + 1] = inner
            end
            out[#out + 1] = pandoc.RawBlock("latex", "\\end{calloutbox}")
            i = i + 1

        elseif b.t == "Div" and b.classes:includes("lane-block") then
            local tone = b.attributes.tone or "evidence"
            local color = LANE_COLORS[tone] or LANE_COLORS.evidence
            local title = tex_escape(b.attributes.title or "Source-map lane")
            out[#out + 1] = pandoc.RawBlock("latex",
                "\\begin{lanebox}{" .. color .. "}{" .. title .. "}")
            for _, inner in ipairs(process(b.content)) do
                out[#out + 1] = inner
            end
            out[#out + 1] = pandoc.RawBlock("latex", "\\end{lanebox}")
            i = i + 1

        else
            local label = bold_only_label(b)
            if label == "Gate" then
                local nxt = blocks[i + 1]
                if nxt and nxt.t == "CodeBlock" then
                    out[#out + 1] = gate_box(nxt.text)
                    i = i + 2
                else
                    out[#out + 1] = story_label("Gate")
                    i = i + 1
                end
            elseif label and STORY_LABELS[label] then
                out[#out + 1] = story_label(label)
                i = i + 1
            else
                out[#out + 1] = b
                i = i + 1
            end
        end
    end
    return out
end

function Pandoc(doc)
    doc.blocks = process(doc.blocks)
    return doc
end
