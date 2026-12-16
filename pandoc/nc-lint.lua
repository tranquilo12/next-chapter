package.path = (debug.getinfo(1, "S").source:match("^@(.*/)") or "./") .. "?.lua;" .. package.path
local common = require("nc-common")

-- nc-lint.lua
-- The Next Chapter dialect linter, run as a Lua filter over the EXACT production AST.
--
-- It is invoked by scripts/nc-lint.sh through the shared defaults file
-- (defaults/next-chapter.yaml), but with `--shift-heading-level-by=0` on the CLI so it
-- sees authored heading levels as written (the production shift of -1 would
-- absorb a stray body "# H1" into the document title, hiding it from the linter).
--
-- The design-system filters (story-style / mermaid / table) are NOT in this run;
-- the linter parses to `native` and needs the un-transformed semantic AST.
--
-- Findings are collected, printed to stderr grouped by severity, and the process
-- exits non-zero if any ERROR-level finding survives. Markdown ASTs carry no
-- source positions, so each finding is anchored by rule + a human-readable
-- context (the offending id / heading text / snippet). markdownlint-cli2
-- complements this with line-precise whitespace/fence/heading mechanics.

local stringify = pandoc.utils.stringify

-- ---------- Configuration ----------------------------------------------------
local REQUIRED_META = { "title" }
local ENUMS = {
    paper = { a4 = true, letter = true },
    palette = { default = true, ["nc-default"] = true, ["ledger-leaf"] = true, conservative = true, saffron = true, riso = true },
    -- layout= is shared by diagrams (portrait|landscape) and tables
    -- (text|full|landscape|transpose|split|appendix); accept the union.
    layout = {
        portrait = true, landscape = true,
        text = true, full = true, transpose = true, split = true, appendix = true,
    },
    width = { text = true, full = true },
    variant = { editorial = true, operational = true },
    reflow = { lr = true },
    navigation = { chapters = true, none = true },
    tables = { flow = true, default = true },
    confidential = nil, -- free text
}
-- Classes an author may legitimately write. Anything else is a likely typo.
local KNOWN_CLASSES = {
    aside = true, ["story-sequence"] = true, gate = true, callout = true,
    ["lane-block"] = true, mermaid = true, ["nc-figure"] = true,
    pagebreak = true, colophon = true, ["part-intro"] = true, -- page-break, end matter, opener intro
    pageref = true, -- append printed page number on internal links in PDF
    -- semantic ink spans, and the tones of a callout (docs/CONVENTIONS.md, section 6)
    gain = true, loss = true, ["verdict-pass"] = true, ["verdict-fail"] = true,
    caveat = true, label = true,
    ["figure-meta"] = true, ["asset-diagram"] = true, -- legacy (also flagged separately)
    unnumbered = true, -- pandoc's own
}
-- Attribute keys allowed on Next Chapter blocks/spans/figures/tables.
local KNOWN_ATTRS = {
    layout = true, maxh = true, title = true, note = true, caption = true,
    alt = true, width = true, variant = true, numeric = true, src = true,
    path = true, tone = true,
    desc = true, part = true, stage = true, plant = true, sprig = true, pagebreak = true, ["component-index"] = true,
    reflow = true, ["lint-allow"] = true,
    nav = true, -- short chapter name for the navigation strip
}
-- Lane tones the lane-block box understands.
local KNOWN_TONES = {
    commercial = true, regulatory = true, execution = true, logistics = true,
    asset = true, procurement = true, evidence = true,
}

-- Glyphs the font profile is known to render (mirrors docs/CONVENTIONS.md's
-- "Symbols, currency, and emoji" list; these map to always-available glyphs in
-- pdf-header.tex). Any other non-ASCII pictographic codepoint is flagged.
local ALLOWED_SYMBOLS = {}
for _, cp in ipairs({
    0x2265, 0x2264, 0x2260, 0x2248, 0x00D7, 0x00F7, 0x00B1, 0x00B7,
    0x2192, 0x2190, 0x2194, 0x2026, 0x2605, 0x2606, 0x2713, 0x2714,
    0x2717, 0x2718, 0x2705, 0x274C,
    -- task-list checkboxes (Pandoc `- [x]`/`- [ ]`); mapped to on-brand marks
    -- in pdf-header.tex (\nccheckedbox / \ncemptybox).
    0x2610, 0x2611, 0x2612,
    -- common typography that always renders (quotes, dashes, nbsp)
    0x2018, 0x2019, 0x201C, 0x201D, 0x2013, 0x2014, 0x00A0,
    0x00A3, 0x20AC, 0x2122, 0x00AE, 0x00A9, 0x00BD, 0x00BC, 0x00BE,
    0x2011,
    0x2212, -- the real minus sign; pdf-header maps it to the math minus
}) do ALLOWED_SYMBOLS[cp] = true end

-- ---------- Finding collection -----------------------------------------------
local findings = {}     -- { severity, rule, msg }
local function add(severity, rule, msg)
    findings[#findings + 1] = { severity = severity, rule = rule, msg = msg }
end
local function err(rule, msg) add("error", rule, msg) end
local function warn(rule, msg) add("warn", rule, msg) end

-- ---------- Per-document allowlist -------------------------------------------
-- Front matter `lint-allow: [raw-latex, ...]` waives named rules for a file
-- (used by the fixture's deliberate raw-LaTeX coverage case).
local allow = {}
local ledger_art = false
local tufte_palette = false -- riso or saffron: the palettes that set numbers in the text face
local function load_allowlist(meta)
    local a = meta and meta["lint-allow"]
    if not a then return end
    if type(a) == "table" and a.t == nil then
        -- MetaList
        for _, v in ipairs(a) do allow[stringify(v)] = true end
    else
        for tok in stringify(a):gmatch("[%w%-]+") do allow[tok] = true end
    end
end
local function allowed(rule) return allow[rule] == true end

-- ---------- Rule: metadata + enums -------------------------------------------
local function lint_meta(meta)
    ledger_art = common.is_ledger(meta)
    tufte_palette = common.is_tufte(meta)
    if ledger_art and meta.art then
        local art = stringify(meta.art):lower():gsub("%s", "")
        if art ~= "full" and art ~= "marks" and art ~= "none" then
            err("meta-enum", "front-matter 'art' must be full, marks, or none")
        end
    end
    if ledger_art and meta.sprig then
        local sprig = stringify(meta.sprig):lower():gsub("%s", "")
        if sprig ~= "on" and sprig ~= "off" then
            err("meta-enum", "front-matter 'sprig' must be on or off")
        end
    end
    -- DOV-126b F4 (OC-4): `fill: on` paints the vine tailpieces and margin vines that
    -- the fill record plans. Like `sprig`, the default is off.
    if ledger_art and meta.fill then
        local fill = stringify(meta.fill):lower():gsub("%s", "")
        if fill ~= "on" and fill ~= "off" then
            err("meta-enum", "front-matter 'fill' must be on or off")
        end
    end
    -- Reader edition: `margin-art: on` paints the specimens that the margin-art
    -- record plans (scripts/plan_margin_art.py). The default is off.
    if meta["margin-art"] then
        local margin = stringify(meta["margin-art"]):lower():gsub("%s", "")
        if margin ~= "on" and margin ~= "off" then
            err("meta-enum", "front-matter 'margin-art' must be on or off")
        end
    end
    if ledger_art and meta["cover-plate"] then
        local plate = stringify(meta["cover-plate"]):lower():gsub("%s", "")
        if plate ~= "cardamom" and plate ~= "pepper" and plate ~= "saffron" and plate ~= "none" then
            err("meta-enum", "front-matter 'cover-plate' must be cardamom, pepper, saffron, or none")
        end
    end
    for _, key in ipairs(REQUIRED_META) do
        local v = meta[key]
        if not v or stringify(v) == "" then
            err("meta-required", "missing required front-matter key: '" .. key .. "'")
        end
    end
    for key, allowed_set in pairs(ENUMS) do
        if allowed_set and meta[key] then
            local val = stringify(meta[key]):lower():gsub("%s", "")
            if val ~= "" and not allowed_set[val] then
                local ok = {}
                for k in pairs(allowed_set) do ok[#ok + 1] = k end
                table.sort(ok)
                err("meta-enum", "front-matter '" .. key .. "' = '" .. val
                    .. "' is not a valid value (allowed: " .. table.concat(ok, ", ") .. ")")
            end
        end
    end
end

-- ---------- Rule: attributes / enums on a Attr ------------------------------
local function lint_attr(attr, where)
    if ledger_art and attr.attributes.plant and attr.attributes.plant ~= "pepper" and attr.attributes.plant ~= "saffron" then
        err("attr-enum", "'plant=' on " .. where .. " must be pepper or saffron")
    end
    if ledger_art and attr.attributes.sprig and attr.attributes.sprig ~= "off" then
        err("attr-enum", "'sprig=' on " .. where .. " must be off")
    end
    -- unknown classes
    for _, c in ipairs(attr.classes) do
        if not KNOWN_CLASSES[c] then
            warn("unknown-class", "unknown Next Chapter class '." .. c .. "' on " .. where
                .. " (typo? known: aside, story-sequence, gate, callout, lane-block, mermaid, nc-figure)")
        end
    end
    -- unknown attributes + enum values
    for k, v in pairs(attr.attributes) do
        if not KNOWN_ATTRS[k] then
            warn("unknown-attr", "unknown attribute '" .. k .. "=' on " .. where)
        end
        if ENUMS[k] and v ~= "" and not ENUMS[k][tostring(v):lower()] then
            local ok = {}
            for kk in pairs(ENUMS[k]) do ok[#ok + 1] = kk end
            table.sort(ok)
            err("attr-enum", "'" .. k .. "=" .. tostring(v) .. "' on " .. where
                .. " is not valid (allowed: " .. table.concat(ok, ", ") .. ")")
        end
    end
    if attr.attributes.tone and not KNOWN_TONES[attr.attributes.tone] then
        local ok = {}
        for k in pairs(KNOWN_TONES) do ok[#ok + 1] = k end
        table.sort(ok)
        warn("unknown-tone", "lane-block tone '" .. attr.attributes.tone
            .. "' is unknown (allowed: " .. table.concat(ok, ", ") .. ")")
    end
end

-- ---------- Walk: headings, ids, links, raw, figures, tables -----------------
local ids = {}                 -- id -> count (explicit ids only)
local defined_targets = {}     -- ids that can be link targets
local link_targets = {}        -- { id, context } internal links to resolve later
local prev_level = nil

local function record_id(id, kind, context)
    if id and id ~= "" then
        ids[id] = (ids[id] or 0) + 1
        defined_targets[id] = true
        if ids[id] == 2 then
            err("dup-id", "duplicate explicit id '#" .. id .. "' (" .. (context or kind) .. ")")
        end
    end
end

local heading_text = common.heading_text

local function lint_heading(h)
    local txt = heading_text(h)
    -- body H1 (authored '#', level 1 here because the linter disables the shift)
    if h.level == 1 then
        err("body-h1", "body heading is an H1 ('# " .. txt .. "') — the document title "
            .. "comes from front matter; start sections at '## '.")
    end
    -- heading-level jump (e.g. ## then ####)
    if prev_level and h.level > prev_level + 1 then
        err("heading-jump", "heading level jumps from H" .. prev_level .. " to H"
            .. h.level .. " at '" .. txt .. "' (don't skip a level)")
    end
    prev_level = h.level
    -- obsolete manual "N." section number
    local first = h.content[1]
    if first and first.t == "Str" and first.text:match("^%d+%.$") then
        err("manual-number", "heading '" .. txt .. "' starts with an obsolete manual "
            .. "section number ('" .. first.text .. "') — remove it; numbering is automatic.")
    end
    record_id(h.identifier, "heading", "heading '" .. txt .. "'")
end

-- collect internal link targets (defer resolution to the end)
local function lint_link(l)
    local tgt = l.target
    if tgt:sub(1, 1) == "#" then
        link_targets[#link_targets + 1] = { id = tgt:sub(2), ctx = stringify(l) }
    end
end

local function lint_raw(fmt, text, is_block)
    if allowed("raw-latex") then return end
    -- deprecated anchors/macros get a precise message; anything else is generic.
    if text:find("\\storystep") then
        err("raw-latex", "raw `\\storystep{…}` in content — use `::: {.story-sequence}`.")
    elseif text:find("\\aside") then
        err("raw-latex", "raw `\\aside{…}`{=latex} in content — use `[…]{.aside}`.")
    elseif text:find("\\hypertarget") then
        err("raw-latex", "raw `\\hypertarget{…}{}`{=latex} — a native `{#id}` heading is "
            .. "its own target; remove it.")
    else
        local snippet = text:gsub("%s+", " "):sub(1, 40)
        err("raw-latex", "raw " .. (is_block and "LaTeX block" or "inline LaTeX")
            .. " in client content: '" .. snippet .. "…' (format=" .. fmt .. ")")
    end
end

local figure_image = common.figure_image

local function lint_figure(fig)
    record_id(fig.identifier, "figure", "figure")
    local cap = fig.caption and fig.caption.long
    local has_cap = cap and #cap > 0 and stringify(cap) ~= ""
    local img = figure_image(fig)
    local has_alt = img and img.caption and #img.caption > 0
    if not has_cap then
        err("figure-caption", "figure" .. (fig.identifier ~= "" and " '#" .. fig.identifier .. "'" or "")
            .. " has no caption (the bracket text of the image).")
    end
    if not has_alt then
        err("figure-alt", "figure" .. (fig.identifier ~= "" and " '#" .. fig.identifier .. "'" or "")
            .. " has no text alternative (add alt=\"…\" to the image).")
    end
    if img then lint_attr(img.attr, "figure image") end
end

local function lint_codeblock_diagram(cb)
    -- an attributed mermaid fence should carry a caption/alt for accessibility
    local is_mermaid, is_asset = false, false
    for _, c in ipairs(cb.classes) do
        if c == "mermaid" then is_mermaid = true end
        if c == "asset-diagram" then is_asset = true end
    end
    if is_asset and not allowed("raw-latex") then
        warn("legacy-asset-diagram", "`.asset-diagram` fence is deprecated — use a native "
            .. "figure ![explanation](src){#id alt=\"…\" layout=…}.")
    end
    if is_mermaid then
        record_id(cb.identifier, "figure", "mermaid figure")
        local a = cb.attributes
        if not (a.caption and a.caption ~= "") then
            warn("figure-caption", "mermaid figure" .. (cb.identifier ~= "" and " '#" .. cb.identifier .. "'" or "")
                .. " has no caption= (add a short explanation).")
        end
        if not (a.alt and a.alt ~= "") then
            warn("figure-alt", "mermaid figure" .. (cb.identifier ~= "" and " '#" .. cb.identifier .. "'" or "")
                .. " has no alt= text alternative.")
        end
        lint_attr(cb.attr, "mermaid fence")
    end
end

-- A paragraph that is nothing but a single attributed diagram image did NOT
-- become a native Figure — pandoc only promotes an image-only paragraph to a
-- Figure when the image has caption (bracket) text. So `![](src){#id alt=…}`
-- (empty brackets) silently stays an inline image with no caption. Flag it.
local function lint_bare_image_para(p)
    local ins = p.content
    if #ins ~= 1 or ins[1].t ~= "Image" then return end
    local img = ins[1]
    local looks_diagram = (img.attributes and img.attributes.layout)
        or (img.src and img.src:find("diagram%-assets"))
        or (img.identifier and img.identifier ~= "")
    if not looks_diagram then return end
    local ref = (img.identifier ~= "" and " '#" .. img.identifier .. "'") or ""
    err("figure-caption", "image" .. ref .. " has no caption, so it is not a figure — "
        .. "give it bracket text: ![explanation](src){#id alt=\"…\"}.")
    -- Alt can live either in the bracket text (empty here) or an alt= attribute.
    local has_alt = (img.caption and #img.caption > 0)
        or (img.attributes and img.attributes.alt and img.attributes.alt ~= "")
    if not has_alt then
        err("figure-alt", "image" .. ref .. " has no text alternative (add alt=\"…\").")
    end
    lint_attr(img.attr, "image")
end

local function lint_table(t)
    local id = t.attr and t.attr.identifier or ""
    record_id(id, "table", "table")
    local cap = t.caption and t.caption.long
    local has_cap = cap and #cap > 0 and stringify(cap) ~= ""
    -- A table given an explicit id but no caption cannot show a title; a table
    -- with neither can't be cross-referenced. Flag a referenced-but-untitled one
    -- after we know the link set; here we require caption when an id is present.
    if id ~= "" and not has_cap then
        err("table-caption", "table '#" .. id .. "' has an id but no caption "
            .. "(add `: Caption. {#" .. id .. "}`).")
    end
    if t.attr then lint_attr(t.attr, "table") end
end

local function lint_div(d)
    if d.classes:includes("figure-meta") then
        if not allowed("raw-latex") then
            warn("legacy-figure-meta", "`::: {.figure-meta}` is deprecated — move title/note/"
                .. "caption onto the figure or table caption.")
        end
    end
    lint_attr(d.attr, "div")
    -- A callout's id is a link target: story-style.lua anchors it inside the box.
    if d.classes:includes("callout") then
        record_id(d.identifier, "callout", "callout '" .. (d.attributes.title or "") .. "'")
    end
end

local function lint_span(s)
    lint_attr(s.attr, "span")
end

-- Inline code marks literal code: a command, a flag, a path, a SHA. In the Tufte palettes
-- a number, a unit or an arrow reads better as text, so a code span that holds only those
-- gets a warning. A git SHA, a :port and a semantic version are literal, and stay silent.
-- A name that holds a number (qvgo8, bf16, k_proj) is an identifier, and stays silent.
local CODE_ARROWS = { ["→"] = true, ["←"] = true, ["↔"] = true, ["->"] = true,
    ["<-"] = true, ["=>"] = true, ["<->"] = true }
local CODE_CONNECTORS = { ["+"] = true, ["-"] = true, ["−"] = true, ["±"] = true, ["×"] = true,
    ["/"] = true, ["≈"] = true, ["~"] = true, ["≤"] = true, ["≥"] = true, ["<"] = true,
    [">"] = true, ["to"] = true }

local function code_is_literal(text)
    if #text >= 7 and #text <= 40 and text:match("^[0-9a-f]+$") then return true end -- git SHA
    if text:match("^:%d+$") then return true end                                     -- :port
    if text:match("^%d+%.%d+%.%d+$") then return true end                            -- semver
    return false
end

-- Lua patterns match bytes, so a sign or an operator of more than one byte (−, ≤, ≈, ×, µ,
-- the en dash) is replaced by its ASCII form before the text is split into tokens, and an
-- arrow stands alone. The result is only for the check; the warning shows the original.
local CODE_ASCII = {
    { "−", "-" }, { "–", "-" }, { "≤", "<" }, { "≥", ">" }, { "≈", "~" },
    { "×", "x" }, { "±", "+" }, { "µ", "u" }, { "μ", "u" },
    { "→", " → " }, { "←", " ← " }, { "↔", " ↔ " },
}

local function code_ascii(text)
    for _, pair in ipairs(CODE_ASCII) do text = text:gsub(pair[1], pair[2]) end
    return text
end

-- Number token: an optional sign, digits with grouping or a decimal point, an optional
-- range (130-145), then an optional % or letter suffix (32k, 12ms, 45%, 100tok/s).
-- A suffix with a digit is a name.
local function code_token_is_number(token)
    local body = token:gsub("^[%+%-~<>]", "")
    if body:match("^%d[%d,%.]*%%?[%a/]*$") then return true end
    return body:match("^%d[%d,%.]*[%-~]%d[%d,%.]*%%?[%a/]*$") ~= nil
end

local function code_is_numeric(text)
    local has_core = false
    local previous_number = false
    for token in code_ascii(text):gmatch("%S+") do
        if CODE_ARROWS[token] then
            has_core = true
            previous_number = false
        elseif code_token_is_number(token) then
            has_core = true
            previous_number = true
        elseif CODE_CONNECTORS[token] then
            previous_number = false
        elseif previous_number and token:match("^[%a/%%]+$") then
            previous_number = false -- a unit word after a number: 20.19 GB
        else
            return false
        end
    end
    return has_core
end

local function lint_code(c)
    if not tufte_palette or allowed("numeric-code") then return end
    local text = c.text:gsub("^%s+", ""):gsub("%s+$", "")
    if text == "" or code_is_literal(text) then return end
    if code_is_numeric(text) then
        warn("numeric-code", "inline code holds a number, unit or arrow ('" .. text:sub(1, 40)
            .. "') — set it as plain text. Code marks literal commands, flags, paths and SHAs.")
    end
end

-- unsupported glyphs
local function lint_str(s)
    for _, cp in utf8.codes(s.text) do
        if cp > 0x2FF and not ALLOWED_SYMBOLS[cp] then
            warn("glyph", string.format(
                "unsupported glyph U+%04X ('%s') for the font profile — use words or a "
                .. "supported mark (see docs/CONVENTIONS.md).", cp, utf8.char(cp)))
        end
    end
end

-- ---------- Resolve deferred internal links ----------------------------------
local function resolve_links()
    for _, lt in ipairs(link_targets) do
        if not defined_targets[lt.id] then
            err("broken-link", "internal link to '#" .. lt.id .. "' ('" .. lt.ctx
                .. "') has no matching heading/figure/table id.")
        end
    end
end

-- ---------- Output -----------------------------------------------------------
local function report_and_exit()
    resolve_links()
    local n_err, n_warn = 0, 0
    for _, f in ipairs(findings) do
        if f.severity == "error" then n_err = n_err + 1 else n_warn = n_warn + 1 end
    end
    local function emit(sev, tag)
        for _, f in ipairs(findings) do
            if f.severity == sev then
                io.stderr:write(string.format("  %s [%s] %s\n", tag, f.rule, f.msg))
            end
        end
    end
    if #findings == 0 then
        io.stderr:write("nc-lint: clean (no findings).\n")
        os.exit(0)
    end
    io.stderr:write(string.format("nc-lint: %d error(s), %d warning(s)\n", n_err, n_warn))
    emit("error", "ERROR")
    emit("warn", "warn ")
    os.exit(n_err > 0 and 1 or 0)
end

return { { Pandoc = function(doc)
    load_allowlist(doc.meta)
    lint_meta(doc.meta)
    doc:walk({
        Header = lint_heading,
        Link = lint_link,
        Figure = lint_figure,
        Table = lint_table,
        Div = lint_div,
        Span = lint_span,
        Code = lint_code,
        CodeBlock = lint_codeblock_diagram,
        -- Only Para (top-level image-only paragraph); a real Figure wraps its
        -- image in a Plain, so handling Para avoids double-reporting.
        Para = lint_bare_image_para,
        Str = lint_str,
        RawInline = function(r) lint_raw(r.format, r.text, false) end,
        RawBlock = function(r) lint_raw(r.format, r.text, true) end,
    })
    report_and_exit()
    return doc
end } }
