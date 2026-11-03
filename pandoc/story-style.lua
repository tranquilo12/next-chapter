-- story-style.lua
-- Consistent styling for the repeating Epic/Story structure and callouts.
--   * strips redundant manual "N." numbering from top-level section titles
--     (LaTeX supplies the identical sequential number as a chip)
--   * turns **Tasks** / **Acceptance criteria** into styled sub-labels
--   * renders ::: {.callout title="..."} and ::: {.lane-block ...} fenced divs
--
-- Phase-1 semantic constructs (authors write meaning, not layout LaTeX):
--   * [text]{.aside}         -> \aside{text}  (Tufte margin note; links stay native)
--   * ::: {.story-sequence}  -> designed \storystep cards, one per ordered-list item
--     (item's leading **Bold.** = card title; the rest, with inline links, = body)
--   * ::: {.gate}            -> the labelled GATE command box, wrapping a code block
--
-- Deprecated-but-still-supported (each emits a build-time warning): raw
--   `\aside{…}`{=latex}, `\storystep{…}`, `\hypertarget{…}{}`{=latex}, and the
--   `**Gate**` + code-block pair. See docs/CONVENTIONS.md.
--
-- HTML preview: this whole filter no-ops (FORMAT guard below), so `.aside`
-- spans, `.story-sequence`/`.gate` divs survive as semantic HTML that the
-- preview CSS styles. Only the LaTeX build transforms them.
if FORMAT ~= "latex" then
    return {}
end

local stringify = pandoc.utils.stringify

-- ---------- Deprecation channel (visible in build stderr) --------------------
local function log_warn(msg)
    if pandoc.log and pandoc.log.warn then
        pandoc.log.warn(msg)
    else
        io.stderr:write("[nc/story-style] " .. msg .. "\n")
    end
end
local warned = {}
local function warn_once(key, msg)
    if warned[key] then return end
    warned[key] = true
    log_warn(msg)
end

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

-- Is the block a diagram? A section led directly by one gets its own page from
-- the diagram's landscape/needspace machinery, so we neither add a \clearpage
-- (would risk a blank page) nor a toc-desc block (would break the
-- heading-travels-with-figure adjacency in mermaid-to-pdf.lua); that filter
-- emits the desc for pulled headings instead.
--
-- Two authoring forms count, matching mermaid-to-pdf.lua's classify():
--   * a legacy fence: ```{.asset-diagram …}` or ```{.mermaid …}` (a CodeBlock);
--   * the semantic native figure: ![explanation](docs/diagram-assets/x.pdf){…}
--     (a pandoc Figure whose image is a diagram asset or carries `layout=`).
-- Missing the native form is what stranded diagram-led section headings on a
-- near-blank page above their figure — this filter must recognise the SAME set
-- of blocks the pull in mermaid-to-pdf.lua does.
local function is_native_diagram_figure(b)
    if b.t ~= "Figure" then return false end
    local img
    for _, blk in ipairs(b.content) do
        pandoc.walk_block(blk, { Image = function(im) if not img then img = im end end })
    end
    if not img then return false end
    local layout = img.attributes and img.attributes.layout
    if layout and layout ~= "" then return true end
    return img.src ~= nil and img.src:find("diagram%-assets") ~= nil
end

local function is_diagram_block(b)
    if not b then return false end
    if b.t == "CodeBlock" then
        for _, c in ipairs(b.classes) do
            if c == "asset-diagram" or c == "mermaid" then return true end
        end
        return false
    end
    return is_native_diagram_figure(b)
end

-- Callouts with at most this much text (about ten lines) stay on one page
-- (calloutboxkeep). Longer ones may break once eight lines fit, so a box never
-- leaves a large gap by moving whole to the next page.
local CALLOUT_KEEP_CHARS = 900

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

-- Render a list of inlines to a LaTeX string (native links become \hyperref).
local function inlines_latex(inlines)
    local s = pandoc.write(pandoc.Pandoc({ pandoc.Plain(inlines) }), "latex")
    return s:gsub("%s+$", ""):gsub("^%s+", "")
end

-- Margin-note length limit. A Tufte aside is a brief note beside the text, not
-- a second column of prose: past this many characters it runs long enough to
-- collide with the next note (non-floating \marginnote cannot push a neighbour
-- out of the way). We warn rather than truncate — the author decides whether to
-- shorten or inline — and the \aside macro itself degrades an over-long note to
-- an inline footnote-style aside so nothing overlaps silently (see pdf-header).
local ASIDE_CHAR_LIMIT = 280

-- [text]{.aside} -> \aside{text}. The macro (pdf-header.tex) already sets the
-- Tufte margin-note style and handles over-long degradation; any native links
-- inside serialise as \hyperref.
local function aside_span(s)
    if not s.classes:includes("aside") then return nil end
    local len = #stringify(s.content)
    if len > ASIDE_CHAR_LIMIT then
        warn_once("aside-length",
            "a margin aside is " .. len .. " characters (limit "
            .. ASIDE_CHAR_LIMIT .. "); long notes risk colliding with the next "
            .. "note. Shorten it, or move essential content into the body — a "
            .. "note must not hold content that appears nowhere else. Over-limit "
            .. "notes are set inline to avoid a silent overlap.")
        -- Degrade: an over-long note is set as an inline parenthetical aside
        -- rather than a margin note, so it can never overlap a neighbour.
        return pandoc.RawInline("latex", "\\ncinlineaside{" .. inlines_latex(s.content) .. "}")
    end
    return pandoc.RawInline("latex", "\\aside{" .. inlines_latex(s.content) .. "}")
end

-- Drop a single trailing "." or ":" from a copied inline list (card titles read
-- cleaner without the sentence punctuation the author writes inside the bold).
local function strip_trailing_punct(inlines)
    local out = {}
    for _, x in ipairs(inlines) do out[#out + 1] = x end
    local n = #out
    if n > 0 and out[n].t == "Str" then
        out[n] = pandoc.Str(out[n].text:gsub("[%.:]%s*$", ""))
    end
    return out
end

-- One \storystep card from an ordered-list item. The item's first block should
-- be a paragraph whose leading Strong is the card title; the remainder (with any
-- native links) is the body. Extra blocks in the item append to the body.
local function story_card(index, item)
    local title_inlines, body_inlines, extra_blocks = {}, {}, {}
    local first = item[1]
    if first and (first.t == "Para" or first.t == "Plain") then
        local ins = first.content
        if ins[1] and ins[1].t == "Strong" then
            title_inlines = strip_trailing_punct(ins[1].content)
            local start = 2
            if ins[2] and ins[2].t == "Space" then start = 3 end
            for k = start, #ins do body_inlines[#body_inlines + 1] = ins[k] end
        else
            for k = 1, #ins do body_inlines[#body_inlines + 1] = ins[k] end
        end
        for k = 2, #item do extra_blocks[#extra_blocks + 1] = item[k] end
    else
        extra_blocks = item
    end
    local title = inlines_latex(title_inlines)
    local body = inlines_latex(body_inlines)
    if #extra_blocks > 0 then
        local tail = pandoc.write(pandoc.Pandoc(extra_blocks), "latex"):gsub("%s+$", "")
        body = (body ~= "" and (body .. "\\par ") or "") .. tail
    end
    return pandoc.RawBlock("latex",
        "\\storystep{" .. index .. "}{" .. title .. "}{" .. body .. "}{}")
end

-- ::: {.story-sequence} wrapping an ordered list -> one \storystep per item.
local function story_sequence(div)
    local list
    for _, b in ipairs(div.content) do
        if b.t == "OrderedList" then list = b; break end
    end
    if not list then return nil end   -- unexpected shape: leave to normal handling
    local out = {}
    for n, item in ipairs(list.content) do
        out[#out + 1] = story_card(n, item)
    end
    return out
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

        elseif b.t == "Div" and b.classes:includes("pagebreak") then
            -- Explicit, validated page-break escape hatch: `::: {.pagebreak}`.
            -- Replaces deriving hard breaks from a manual section number. Any
            -- content inside the div is processed after the break (normally
            -- empty). This is the ONLY author-facing way to force a \clearpage.
            out[#out + 1] = pandoc.RawBlock("latex", "\\clearpage")
            for _, inner in ipairs(process(b.content)) do out[#out + 1] = inner end
            i = i + 1

        elseif b.t == "Header" then
            -- Section-level headings (level 2) may carry a `part=` opener and a
            -- `desc=` annotated-contents line. A heading immediately followed by
            -- a diagram OR a table is PULLED onto that block's page by the
            -- downstream filter (mermaid-to-pdf.lua / latex-table-layout.lua),
            -- which re-emits its part/desc there; we skip those here so we do not
            -- (a) double-emit and (b) insert a toc RawBlock between the heading
            -- and the block, which would break the pull's heading-adjacency scan
            -- and strand the heading on a near-empty page above the figure/table.
            local part = b.attributes and b.attributes.part
            local desc = b.attributes and b.attributes.desc
            local diagram_led = is_diagram_block(blocks[i + 1])
            local table_led = blocks[i + 1] and blocks[i + 1].t == "Table"
            local pulled_led = diagram_led or table_led
            local is_section = (b.level == 2)
            -- Page flow (Phase 3): a `part=` heading is a designed opener and
            -- starts a fresh page. We NO LONGER derive a hard break from the
            -- mere presence of a manual section number — ordinary sections flow
            -- continuously (the heading \needspace keeps them with their text),
            -- and `::: {.pagebreak}` is the explicit escape hatch.
            if is_section and part and part ~= "" and not pulled_led then
                if seen_section then
                    out[#out + 1] = pandoc.RawBlock("latex", "\\clearpage")
                end
                out[#out + 1] = pandoc.RawBlock("latex",
                    "\\addtocontents{toc}{\\protect\\nctocpart{" .. tex_escape(part) .. "}}")
            end
            out[#out + 1] = strip_manual_number(b)
            if is_section and desc and desc ~= "" and not pulled_led then
                out[#out + 1] = pandoc.RawBlock("latex",
                    "\\addtocontents{toc}{\\protect\\nctocdescline{" .. tex_escape(desc) .. "}}")
            end
            if is_section then seen_section = true end
            i = i + 1

        elseif b.t == "Div" and b.classes:includes("story-sequence") then
            local cards = story_sequence(b)
            if cards then
                for _, c in ipairs(cards) do out[#out + 1] = c end
            else
                -- Not an ordered list inside: fall back to processing contents.
                for _, inner in ipairs(process(b.content)) do out[#out + 1] = inner end
            end
            i = i + 1

        elseif b.t == "Div" and b.classes:includes("gate") then
            local code = nil
            for _, inner in ipairs(b.content) do
                if inner.t == "CodeBlock" then code = inner; break end
            end
            if code then
                out[#out + 1] = gate_box(code.text)
            else
                out[#out + 1] = story_label("Gate")
                for _, inner in ipairs(process(b.content)) do out[#out + 1] = inner end
            end
            i = i + 1

        elseif b.t == "Div" and b.classes:includes("callout") then
            -- A short callout stays on one page (calloutboxkeep), so its title is
            -- never stranded at the foot of a page. A long one may break, but
            -- needs a few lines before it starts. An id on the div becomes a link
            -- target inside the box, next to its title.
            local title = tex_escape(b.attributes.title or "At a glance")
            local short = #stringify(b.content) <= CALLOUT_KEEP_CHARS
            local env = short and "calloutboxkeep" or "calloutbox"
            local pre = short and "" or "\\needspace{8\\baselineskip}"
            local anchor = ""
            if b.identifier and b.identifier ~= "" then
                anchor = "\\phantomsection\\hypertarget{" .. b.identifier
                    .. "}{}\\label{" .. b.identifier .. "}"
            end
            out[#out + 1] = pandoc.RawBlock("latex",
                pre .. "\\begin{" .. env .. "}[" .. title .. "]" .. anchor)
            for _, inner in ipairs(process(b.content)) do
                out[#out + 1] = inner
            end
            out[#out + 1] = pandoc.RawBlock("latex", "\\end{" .. env .. "}")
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
                    warn_once("gate",
                        "deprecated `**Gate**` + code block — wrap the command in "
                        .. "`::: {.gate}` … `:::` instead. See docs/CONVENTIONS.md.")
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

-- Warn once per deprecated raw-LaTeX construct still present in the source.
-- Legacy \storystep parses as RawBlock (Format "tex"); \aside / \hypertarget as
-- RawInline (Format "latex") — match both raw formats.
local function scan_deprecated(doc)
    local function check(text)
        if text:find("\\storystep") then
            warn_once("raw-storystep",
                "deprecated raw `\\storystep{…}` — use a `::: {.story-sequence}` "
                .. "ordered list instead. See docs/CONVENTIONS.md.")
        end
        if text:find("\\aside") then
            warn_once("raw-aside",
                "deprecated raw `\\aside{…}`{=latex} — use a `[…]{.aside}` span "
                .. "instead. See docs/CONVENTIONS.md.")
        end
        if text:find("\\hypertarget") then
            warn_once("raw-hypertarget",
                "deprecated raw `\\hypertarget{…}{}`{=latex} anchor — a native "
                .. "heading `{#id}` is its own cross-reference target. Remove it. "
                .. "See docs/CONVENTIONS.md.")
        end
    end
    doc:walk({
        RawInline = function(r) check(r.text) end,
        RawBlock = function(r) check(r.text) end,
    })
end

function Pandoc(doc)
    scan_deprecated(doc)
    -- Convert semantic asides before block processing (inline pass).
    doc = doc:walk({ Span = aside_span })
    doc.blocks = process(doc.blocks)
    return doc
end
