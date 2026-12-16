package.path = (debug.getinfo(1, "S").source:match("^@(.*/)") or "./") .. "?.lua;" .. package.path
local common = require("nc-common")

-- story-style.lua
-- Consistent styling for the repeating Epic/Story structure and callouts.
--   * strips redundant manual "N." numbering from top-level section titles
--     (LaTeX supplies the identical sequential number as a chip)
--   * turns **Tasks** / **Acceptance criteria** into styled sub-labels
--   * renders ::: {.callout title="..."} and ::: {.lane-block ...} fenced divs
--
-- Phase-1 semantic constructs (authors write meaning, not layout LaTeX):
--   * [text]{.aside}         -> \aside{text}  (Tufte margin note; links stay native)
--   * ::: {.story-sequence}  -> a native ordered list with hanging numbers
--     (the leading bold phrase and the body links stay in the list)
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
local warn_once = common.warning_channel("[nc/story-style] ")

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
local removed_plates = {}
local part_sections = {}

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
local is_native_diagram_figure = common.is_native_diagram_figure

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
-- The tagged profile cannot keep a callout in a box. Its short callout reserves
-- room for the callout. Directly after a heading, that reserve goes before the
-- heading, so the heading moves with the callout instead of staying alone.
local TAGGED = os.getenv("NC_PROFILE") == "accessible"
local LEDGER = false
local READER = false
local TUFTE = false
local pending_initial = false
-- Section sprigs (front matter `sprig: on`). Each Part uses the three forms of
-- its plant in turn, counted over all of its level-2 sections, so a removal
-- does not change the form of another section.
local SPRIGS = false
local removed_sprigs = {}
local sprig_plant, sprig_count = nil, 0
local TAGGED_HEADING_RESERVE = "\\Needspace{16\\baselineskip}"

local tex_escape = common.escape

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

-- Semantic ink spans: [text]{.gain} -> \ncgain{text}. The class names the meaning;
-- the header macro (shared.tex, semantic_inks) picks the ink and the face. The macro
-- name is a literal string, so that check_header_macros.py sees it. The span returns
-- the opening raw text, the original inlines, and the closing brace, so that
-- stringify() still measures the text of a table cell.
local SEMANTIC_SPANS = {
    gain = "\\ncgain{",
    loss = "\\ncloss{",
    ["verdict-pass"] = "\\ncverdictpass{",
    ["verdict-fail"] = "\\ncverdictfail{",
    caveat = "\\nccaveat{",
    label = "\\nclabel{",
}

local function semantic_span(s)
    for _, class in ipairs(s.classes) do
        local open = SEMANTIC_SPANS[class]
        if open then
            local out = pandoc.Inlines({ pandoc.RawInline("latex", open) })
            out:extend(s.content)
            out:insert(pandoc.RawInline("latex", "}"))
            return out
        end
    end
    return nil
end

-- [text]{.aside} -> \aside{text}. The macro (pdf-header.tex) already sets the
-- Tufte margin-note style and handles over-long degradation; any native links
-- inside serialise as \hyperref. A semantic span inside the note is converted first,
-- so that it keeps its ink in the margin.
local function aside_span(s)
    if not s.classes:includes("aside") then return semantic_span(s) end
    s.content = pandoc.Inlines(s.content):walk({ Span = semantic_span })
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

-- Keep the actual ordered list. Pandoc preserves numbering, links, nested blocks
-- and list semantics on both the ordinary and tagged paths.
local function story_sequence(div)
    local found = false
    local out = {pandoc.RawBlock("latex", "\\begin{ncstory}")}
    for _, block in ipairs(div.content) do
        if block.t == "OrderedList" then found = true end
        out[#out + 1] = block
    end
    if not found then return nil end
    out[#out + 1] = pandoc.RawBlock("latex", "\\end{ncstory}")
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

        elseif not LEDGER and b.t == "Div" and b.classes:includes("part-intro") then
            -- Introductions are part of the Ledger opener, not the old look.
            i = i + 1

        elseif LEDGER and b.t == "Div" and b.classes:includes("colophon") then
            out[#out + 1] = pandoc.RawBlock("latex", "\\clearpage")
            out[#out + 1] = pandoc.RawBlock("latex", "\\ncendbegin")
            for _, inner in ipairs(process(b.content)) do out[#out + 1] = inner end
            out[#out + 1] = pandoc.RawBlock("latex", "\\ncendend\\nctailpieceslot")
            i = i + 1

        elseif READER and b.t == "Div" and b.classes:includes("colophon") then
            for _, inner in ipairs(process(b.content)) do out[#out + 1] = inner end
            out[#out + 1] = pandoc.RawBlock("latex", "\\nctailpieceslot")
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
            if LEDGER and is_section and b.attributes.pagebreak == "true"
                and not (part and part ~= "") then
                out[#out + 1] = pandoc.RawBlock("latex", "\\clearpage")
            end
            -- Page flow (Phase 3): a `part=` heading is a designed opener and
            -- starts a fresh page. We NO LONGER derive a hard break from the
            -- mere presence of a manual section number — ordinary sections flow
            -- continuously (the heading \needspace keeps them with their text),
            -- and `::: {.pagebreak}` is the explicit escape hatch.
            if is_section and part and part ~= "" and (not pulled_led or LEDGER) then
                if seen_section then
                    out[#out + 1] = pandoc.RawBlock("latex", "\\clearpage")
                end
                local plant = b.attributes.plant or ""
                local tocpart = (LEDGER or READER) and plant ~= "" and
                    ("\\nctocpartwithplant{" .. tex_escape(part) .. "}{" .. tex_escape(plant) .. "}") or
                    ("\\nctocpart{" .. tex_escape(part) .. "}")
                out[#out + 1] = pandoc.RawBlock("latex",
                    "\\addtocontents{toc}{\\protect" .. tocpart .. "}")
                if READER then
                    -- Prevent latex-table-layout.lua from re-emitting a duplicate \nctocpart
                    -- when this section header is pulled onto a table block.
                    b.attributes.part = nil
                end
                if LEDGER then
                    local number, title = part:match("^(.-)%s+—%s+(.+)$")
                    local intro = blocks[i + 1]
                    local has_intro = intro and intro.t == "Div" and intro.classes:includes("part-intro")
                    local mode = has_intro and "opener" or (removed_plates[b.identifier] and "inflow" or "margin")
                    out[#out + 1] = pandoc.RawBlock("latex", "\\ncpartmode{" .. mode .. "}{" .. tex_escape(b.identifier) .. "}\\hypertarget{ncart-" .. tex_escape(b.identifier) .. "}{}")
                    out[#out + 1] = pandoc.RawBlock("latex", "\\ncpartband{" .. tex_escape(number or part) .. "}{" .. tex_escape(title or "") .. "}{" .. tex_escape(b.attributes.plant or "") .. "}")
                    if has_intro then
                        out[#out + 1] = pandoc.RawBlock("latex", "\\ncintrobegin")
                        for _, paragraph in ipairs(intro.content) do out[#out + 1] = paragraph end
                        out[#out + 1] = pandoc.RawBlock("latex", "\\ncintroend")
                        out[#out + 1] = pandoc.RawBlock("latex", "\\ncpartliststart")
                        for _, section in ipairs(part_sections[b.identifier] or {}) do
                            out[#out + 1] = pandoc.RawBlock("latex", "\\ncpartentry{" .. tex_escape(section.title) .. "}{" .. tex_escape(section.id) .. "}")
                        end
                        out[#out + 1] = pandoc.RawBlock("latex", "\\ncpartlistend\\ncpartopenerend{" .. tex_escape(plant) .. "}")
                        table.remove(blocks, i + 1)
                    end
                    pending_initial = true
                end
            end
            if (LEDGER or READER) and is_section then
                if part and part ~= "" then
                    local plant = b.attributes.plant
                    sprig_plant = (plant == "pepper" or plant == "saffron") and plant or nil
                    sprig_count = 0
                end
                -- A heading that a figure or table takes to its page gets no sprig:
                -- that page is a landscape or full-measure page. The tagged
                -- profile has no section sprig. Unnumbered sections in reader
                -- edition (Scope, Evidence register) stay clean without sprigs.
                local skip_unnumbered = READER and b.classes and b.classes:includes("unnumbered")
                if sprig_plant and not skip_unnumbered then
                    sprig_count = sprig_count + 1
                    if SPRIGS and not TAGGED and not pulled_led and b.identifier ~= ""
                        and b.attributes.sprig ~= "off" and not removed_sprigs[b.identifier] then
                        out[#out + 1] = pandoc.RawBlock("latex", "\\ncsprigarm{"
                            .. tex_escape(b.identifier) .. "}{" .. sprig_plant .. "}{"
                            .. ((sprig_count - 1) % 3 + 1) .. "}")
                    end
                end
            end
            -- Tufte: a third or fourth level heading reserves its first lines before it
            -- starts, so that the heading and its link target stay on one page. The
            -- reserve goes before the heading, ahead of any target that the writer sets.
            -- It is not set when a table or figure takes the heading to its own page, nor
            -- when the heading follows a heading or a contents line: the pull logic of the
            -- table and figure filters needs those blocks next to each other.
            if TUFTE and (b.level == 3 or b.level == 4) and not pulled_led then
                local after = blocks[i + 2]
                local intro_led = common.is_short_intro(blocks[i + 1])
                    and after ~= nil and (after.t == "Table" or is_diagram_block(after))
                local last = out[#out]
                local follows_heading = last ~= nil
                    and (last.t == "Header" or common.is_toc_raw_block(last))
                if not intro_led and not follows_heading then
                    out[#out + 1] = pandoc.RawBlock("latex", "\\needspace{4\\baselineskip}")
                end
            end
            out[#out + 1] = strip_manual_number(b)
            if is_section and desc and desc ~= "" and (not pulled_led or (LEDGER and part and part ~= "")) then
                out[#out + 1] = pandoc.RawBlock("latex",
                    "\\addtocontents{toc}{\\protect\\nctocdescline{" .. tex_escape(desc) .. "}}")
            end
            if LEDGER and is_section and desc and desc ~= "" then
                local next_block = blocks[i + 1]
                if next_block and (next_block.t == "Para" or next_block.t == "Plain") then
                    next_block.content:insert(1, pandoc.RawInline("latex",
                        "{\\nctypelead\\itshape " .. tex_escape(desc) .. "\\par}"))
                else
                    out[#out + 1] = pandoc.Para({
                        pandoc.RawInline("latex", "{\\nctypelead\\itshape "),
                        pandoc.Str(desc), pandoc.RawInline("latex", "}")})
                end
            end
            if LEDGER and is_section and part and part ~= "" and pulled_led then
                out[#out + 1] = pandoc.RawBlock("latex", "\\relax")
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
            -- A short callout cannot break, so a heading directly above it needs the
            -- room of the whole callout, or the heading stays alone at the foot of a
            -- page. The reserve goes before the heading. Its toc line (`desc=`) sits
            -- between the heading and the callout, so the search skips that line.
            if short then
                local at = #out
                while at > 0 and common.is_toc_raw_block(out[at]) do at = at - 1 end
                if at > 0 and out[at].t == "Header" then
                    table.insert(out, at, pandoc.RawBlock("latex", TAGGED_HEADING_RESERVE))
                end
            end
            -- Tone: `.verdict-fail` takes the fail ink, `.caveat` the muted ink. The group
            -- keeps the tone inside this box; the box macros read ncCalloutRule.
            local tone = nil
            if b.classes:includes("verdict-fail") then
                tone = "ncFail"
            elseif b.classes:includes("caveat") then
                tone = "ncMuted"
            end
            local anchor = common.anchor_latex(b.identifier)
            out[#out + 1] = pandoc.RawBlock("latex",
                pre .. (tone and ("\\begingroup\\ncsetcallouttone{" .. tone .. "}") or "")
                .. "\\begin{" .. env .. "}[" .. title .. "]" .. anchor)
            for _, inner in ipairs(process(b.content)) do
                out[#out + 1] = inner
            end
            out[#out + 1] = pandoc.RawBlock("latex",
                "\\end{" .. env .. "}" .. (tone and "\\endgroup" or ""))
            i = i + 1

        elseif b.t == "Div" and b.classes:includes("lane-block") then
            local tone = b.attributes.tone or "evidence"
            local color = LANE_COLORS[tone] or LANE_COLORS.evidence
            local title = tex_escape(b.attributes.title or "Source-map lane")
            local env = LEDGER and "nclanekey" or "lanebox"
            if LEDGER then
                local lines = math.ceil(#stringify(b.content) / 52) + 4
                out[#out + 1] = pandoc.RawBlock("latex", "\\Needspace{" .. lines .. "\\baselineskip}")
            end
            out[#out + 1] = pandoc.RawBlock("latex",
                "\\begin{" .. env .. "}{" .. color .. "}{" .. title .. "}")
            for _, inner in ipairs(process(b.content)) do
                out[#out + 1] = inner
            end
            out[#out + 1] = pandoc.RawBlock("latex", "\\end{" .. env .. "}")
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
                if LEDGER and pending_initial and (b.t == "Para" or b.t == "Plain") then
                    for n, inline in ipairs(b.content) do
                        if inline.t == "Str" then
                            local first, rest = inline.text:match("^(%a)(.*)$")
                            if first then
                                b.content[n] = pandoc.RawInline("latex", "{\\ncinitial\\fontsize{30bp}{30bp}\\selectfont " .. tex_escape(first) .. "}")
                                if rest ~= "" then b.content:insert(n + 1, pandoc.Str(rest)) end
                                pending_initial = false
                                break
                            end
                        end
                    end
                end
                if LEDGER and (b.t == "Para" or b.t == "Plain") then
                    local inlines = {}
                    for index, inline in ipairs(b.content) do
                        local next_index = index + 1
                        while b.content[next_index] and b.content[next_index].t == "Space" do
                            next_index = next_index + 1
                        end
                        local following = b.content[next_index]
                        local defined = following and following.t == "Str" and following.text:match("^%(")
                        if inline.t == "Strong" and not defined then
                            for _, child in ipairs(inline.content) do inlines[#inlines + 1] = child end
                        else
                            inlines[#inlines + 1] = inline
                        end
                    end
                    b.content = pandoc.Inlines(inlines)
                end
                out[#out + 1] = b
                i = i + 1
            end
        end
    end
    return out
end

-- Fill by rule (front matter `fill: on`; DOV-126b F4, OC-4). `check_art.py --source`
-- writes `<source>.art-fill.json`: the vine tailpieces (by page) and the margin
-- vines (by heading id) that rules T and V plan. This function reads the record
-- and applies guard 1 of fill-by-rule 7.3: the record must hold the SHA-1 of the
-- source and of the removal list that this build reads. Then it gives the plan to
-- metadata.lua as three strings, which the header turns into paint calls. A record
-- that fails the guard gives no fill and one warning. A missing record gives no
-- fill and no warning, because the first build of a source comes before its first
-- check. The tagged profile paints no fill (it has no fill macros).
local FILL_RECORD_VERSION = 1

local function read_bytes(path)
    local file = io.open(path, "rb")
    if not file then return nil end
    local data = file:read("*a")
    file:close()
    return data
end

-- A JSON number is a Lua float. Write it as a whole number or with one decimal.
local function whole(value) return string.format("%d", math.floor(tonumber(value) + 0.5)) end
local function tenths(value) return string.format("%.1f", tonumber(value)) end

local function fill_plan(doc, part_plants)
    if TAGGED or stringify(doc.meta.fill or ""):lower():gsub("%s", "") ~= "on" then return nil end
    local input = PANDOC_STATE.input_files[1]
    local text = input and read_bytes(input .. ".art-fill.json")
    if not text then return nil end
    local function stale(reason)
        warn_once("fill-record", "fill record is stale: " .. reason .. "; no fill is painted. "
            .. "Run the art check on the new build to write the record again.")
        return nil
    end
    local ok, record = pcall(pandoc.json.decode, text)
    if not ok or type(record) ~= "table" then return stale("the record cannot be read") end
    if record.version ~= FILL_RECORD_VERSION then
        return stale("the record has version " .. tostring(record.version) .. ", not " .. FILL_RECORD_VERSION)
    end
    if record["source-sha1"] ~= pandoc.utils.sha1(read_bytes(input) or "") then
        return stale("the source changed")
    end
    if record["removals-sha1"] ~= pandoc.utils.sha1(read_bytes(input .. ".art-removals.json") or "") then
        return stale("the removal list changed")
    end
    local tails, vines = {}, {}
    for _, entry in ipairs(record.tailpieces or {}) do
        local plant = part_plants[entry.part]
        if (plant == "pepper" or plant == "saffron") and tostring(entry.step):match("^[sml]$")
            and tonumber(entry.page) and tonumber(entry.space) then
            tails[#tails + 1] = whole(entry.page) .. "/" .. plant .. "/" .. entry.step .. "/" .. tenths(entry.space)
        else
            warn_once("fill-entry", "the fill record has a tailpiece for page " .. tostring(entry.page)
                .. " that no Part of this source can carry: it is not painted")
        end
    end
    for _, entry in ipairs(record.vines or {}) do
        -- The id is written as the sprig arm writes it, so that TeX finds the same name.
        if type(entry.id) == "string" and entry.id ~= "" and not entry.id:find("[/,{}%%#]") and tonumber(entry.drop) then
            vines[#vines + 1] = tex_escape(entry.id) .. "/" .. tenths(entry.drop)
        end
    end
    if #tails == 0 and #vines == 0 then return nil end
    return pandoc.MetaMap({
        tails = pandoc.MetaString(table.concat(tails, ",")),
        vines = pandoc.MetaString(table.concat(vines, ",")),
        pages = pandoc.MetaString(whole(record.pages)),
    })
end

-- Reader margin art (front matter `margin-art: on`). `scripts/plan_margin_art.py`
-- measures the empty margin gaps of a build and writes `<source>.margin-art.json`:
-- one drawn specimen for each gap, with its page and box in PDF points (top-left
-- origin). The record holds the SHA-1 of the source; a changed source gives no art
-- and one warning, so stale art never lands on moved text. A missing record gives
-- no art and no warning. `NC_MARGIN_ART=off` gives no art (the planner's build).
-- The result is a string of \ncmarginartitem calls for metadata.lua.
local MARGIN_ART_VERSION = 1

local function margin_art_plan(doc)
    if TAGGED or not READER then return nil end
    if stringify(doc.meta["margin-art"] or ""):lower():gsub("%s", "") ~= "on" then return nil end
    if (os.getenv("NC_MARGIN_ART") or ""):lower() == "off" then return nil end
    local input = PANDOC_STATE.input_files[1]
    local text = input and read_bytes(input .. ".margin-art.json")
    if not text then return nil end
    local function stale(reason)
        warn_once("margin-art-record", "margin-art record is stale: " .. reason .. "; no margin art is painted. "
            .. "Run scripts/plan_margin_art.py on the new build to write the record again.")
        return nil
    end
    local ok, record = pcall(pandoc.json.decode, text)
    if not ok or type(record) ~= "table" then return stale("the record cannot be read") end
    if record.version ~= MARGIN_ART_VERSION then return stale("the record has another version") end
    if record["source-sha1"] ~= pandoc.utils.sha1(read_bytes(input) or "") then
        return stale("the source changed")
    end
    local dir = input:match("^(.*)/[^/]*$") or "."
    if dir:sub(1, 1) ~= "/" then dir = pandoc.system.get_working_directory() .. "/" .. dir end
    local calls = {}
    for _, item in ipairs(record.items or {}) do
        local file = type(item.file) == "string" and item.file or ""
        if tonumber(item.page) and tonumber(item.x) and tonumber(item.y) and tonumber(item.w) and tonumber(item.h)
            and file ~= "" and not file:find("[{}%%#\\]") then
            calls[#calls + 1] = "\\ncmarginartitem{" .. whole(item.page) .. "}{" .. tenths(item.x) .. "}{"
                .. tenths(item.y) .. "}{" .. tenths(item.w) .. "}{" .. tenths(item.h) .. "}{" .. dir .. "/" .. file .. "}"
        end
    end
    if #calls == 0 then return nil end
    return pandoc.MetaString(table.concat(calls, "\n"))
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

return { { Pandoc = function(doc)
    LEDGER = common.is_ledger(doc.meta)
    TUFTE = common.is_tufte(doc.meta)
    local reader = common.is_reader_edition(doc.meta)
    READER = reader
    -- Printed link cue: the reader edition and the other Tufte palettes underline a
    -- link, so that its meaning does not rest on colour alone. The tagged profile
    -- keeps its colour links.
    local underline_links = reader or (common.is_tufte(doc.meta) and not TAGGED)
    if READER then
        SPRIGS = stringify(doc.meta.sprig or ""):lower():gsub("%s", "") == "on"
        doc.meta["nc-margin-art"] = margin_art_plan(doc)
    end
    -- Add printed link cues (reader edition), non-breaking short inline commands,
    -- and dynamic page references (.pageref) before tables and asides become raw LaTeX.
    doc = doc:walk({
        Code = function(code)
            if reader and #code.text <= 28 and code.text:find(" ", 1, true) then
                code.text = code.text:gsub(" ", "\194\160")
                return code
            end
        end,
        Link = function(link)
            local changed = false
            if underline_links and stringify(link.content) ~= "" then
                link.content:insert(1, pandoc.RawInline("latex", "\\uline{"))
                link.content:insert(pandoc.RawInline("latex", "}"))
                changed = true
            end
            if link.classes:includes("pageref") then
                local target_id = link.target:match("^#([%w%-_:.]+)$")
                if target_id then
                    return { link, pandoc.RawInline("latex", "~(p.~\\pageref*{" .. target_id .. "})") }
                end
            end
            if changed then return link end
        end,
    })
    if LEDGER then
        local input = PANDOC_STATE.input_files[1]
        if input then
            local file = io.open(input .. ".art-removals.json", "r")
            if file then
                local data = pandoc.json.decode(file:read("*a"))
                file:close()
                for _, item in ipairs(data.removals or {}) do
                    if item.kind == "plate" and item.id then removed_plates[item.id] = true end
                    if item.kind == "sprig" and item.id then removed_sprigs[item.id] = true end
                end
            end
        end
        SPRIGS = stringify(doc.meta.sprig or ""):lower():gsub("%s", "") == "on"
        local part_id = nil
        local part_plants = {}
        for _, block in ipairs(doc.blocks) do
            if block.t == "Header" and block.level == 2 then
                if block.attributes.part and block.attributes.part ~= "" then
                    part_id = block.identifier
                    part_sections[part_id] = {}
                    part_plants[part_id] = block.attributes.plant
                end
                if part_id then
                    part_sections[part_id][#part_sections[part_id] + 1] = {id = block.identifier, title = stringify(block.content)}
                end
            end
        end
        local stages, indexes = {}, {}
        local current = nil
        for _, block in ipairs(doc.blocks) do
            if block.t == "Figure" then
                local image = common.figure_image(block)
                local stage = block.attributes.stage or (image and image.attributes.stage)
                if stage and block.identifier ~= "" then
                    stages[#stages + 1] = pandoc.MetaMap({ id = block.identifier, name = stage })
                end
            end
            if block.t == "Header" then
                if block.attributes.stage then
                    stages[#stages + 1] = pandoc.MetaMap({ id = block.identifier, name = block.attributes.stage })
                end
                if block.level == 2 then
                    current = block.attributes["component-index"] and block.identifier or nil
                    if current then indexes[current] = {} end
                end
            elseif current and block.t == "Figure" and block.identifier ~= "" then
                indexes[current][#indexes[current] + 1] = pandoc.MetaString(block.identifier)
            end
        end
        doc.meta["nc-stages"] = pandoc.MetaList(stages)
        doc.meta["nc-fill"] = fill_plan(doc, part_plants)
        local map = {}
        for id, ids in pairs(indexes) do map[id] = pandoc.MetaList(ids) end
        doc.meta["nc-indexes"] = pandoc.MetaMap(map)
    end
    scan_deprecated(doc)
    -- Convert semantic asides before block processing (inline pass).
    doc = doc:walk({ Span = aside_span })
    doc.blocks = process(doc.blocks)
    return doc
end } }
