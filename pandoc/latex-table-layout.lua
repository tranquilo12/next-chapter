-- latex-table-layout.lua
-- Render pipe/grid tables as robust, auto-wrapping tables with an automatic
-- text-width/full-width policy. Fixes the previous zero-width column collapse:
-- every column is an auto-wrapping tabularx X column with content-weighted
-- widths, a coloured header band, zebra striping, booktabs rules, and
-- page-break support.
--
-- Phase-1: width and title come from NATIVE table attributes and the native
-- Pandoc caption:  `: Caption. {#tbl-id width="full"}`. The legacy trailing
-- `::: {.figure-meta}` block is still consumed (with a deprecation warning) so
-- existing reports keep building.
--
-- HTML preview: this filter no-ops (FORMAT guard below); the native table
-- survives to pandoc's HTML writer and is styled by the preview CSS.
if FORMAT ~= "latex" then
    return {}
end

local stringify = pandoc.utils.stringify

-- ---------- Deprecation channel (visible in build stderr) --------------------
local function log_warn(msg)
    if pandoc.log and pandoc.log.warn then
        pandoc.log.warn(msg)
    else
        io.stderr:write("[nc/table] " .. msg .. "\n")
    end
end
local warned = {}
local function warn_once(key, msg)
    if warned[key] then return end
    warned[key] = true
    log_warn(msg)
end

-- Native table width attribute ("text" | "full"), or nil.
local function native_width(tbl)
    local a = tbl.attr and tbl.attr.attributes
    local w = a and a.width or nil
    if w == "" then w = nil end
    return w
end

-- Native table visual variant ("editorial" | "operational"), or nil. Editorial
-- (booktabs, no header fill, no zebra) is the document default; a table opts
-- into the filled/zebra look with variant="operational". Unknown values warn
-- once and fall through to the default.
local function native_variant(tbl)
    local a = tbl.attr and tbl.attr.attributes
    local v = a and a.variant or nil
    if not v or v == "" then return nil end
    v = v:lower():gsub("%s", "")
    if v == "editorial" or v == "operational" then
        return v
    end
    warn_once("table-variant",
        "unknown table variant=\"" .. v .. "\" — expected editorial | operational; "
        .. "using the editorial default.")
    return nil
end

-- Native numeric-column declaration: `numeric="2,3"` lists the 1-based column
-- indices to render as decimal-aligned numeric columns (siunitx S when
-- available, else right-aligned text). Returns a set {[col]=true} or nil.
-- Out-of-range or non-integer entries warn once and are skipped.
local function native_numeric(tbl, ncols)
    local a = tbl.attr and tbl.attr.attributes
    local raw = a and a.numeric or nil
    if not raw or raw == "" then return nil end
    local set = nil
    for tok in raw:gmatch("[^,%s]+") do
        local n = tonumber(tok)
        if n and n == math.floor(n) and n >= 1 and n <= ncols then
            set = set or {}
            set[n] = true
        else
            warn_once("table-numeric",
                "table numeric=\"" .. raw .. "\" has an out-of-range or non-integer "
                .. "column index (" .. tok .. "); ignoring that entry.")
        end
    end
    return set
end

local function latex_escape(s)
    return s:gsub("\\", "\\textbackslash{}")
        :gsub("([%%$&#_{}])", "\\%1")
        :gsub("~", "\\textasciitilde{}")
        :gsub("%^", "\\textasciicircum{}")
end

local function blocks_latex(blocks)
    local s = pandoc.write(pandoc.Pandoc(blocks), "latex")
    return s:gsub("%s+$", "")
end

local function attr_value(block, key)
    return block.attributes and block.attributes[key] or nil
end

local function is_figure_meta(block)
    return block
        and block.t == "Div"
        and block.classes
        and block.classes:includes("figure-meta")
end

local function figure_meta(block)
    if not is_figure_meta(block) then return nil end
    local body = block.content or {}
    if #body == 0 then body = nil end
    local title = attr_value(block, "title")
    if title == "" then title = nil end
    local note = attr_value(block, "note")
    if note == "" then note = nil end
    local width = attr_value(block, "width")
    if width == "" then width = nil end
    return {
        title = title,
        note = note,
        body = body,
        width = width,
    }
end

local function figure_title(title, note, fallback)
    local shown = title
    if (not shown or shown == "") and note then shown = fallback end
    if not shown then return nil end
    if note and note ~= "" then
        return pandoc.RawBlock("latex", "\\ncfiguretitlewithnote{"
            .. latex_escape(note)
            .. "}{" .. latex_escape(shown) .. "}")
    end
    return pandoc.RawBlock("latex", "\\ncfiguretitle{" .. latex_escape(shown) .. "}")
end

local function figure_explanation(blocks)
    if not blocks or #blocks == 0 then return nil end
    return pandoc.RawBlock("latex", "\\begin{ncfigureexplanation}\n"
        .. blocks_latex(blocks)
        .. "\n\\end{ncfigureexplanation}")
end

-- Insert break opportunities inside long URL-ish tokens (domains, paths) so
-- they wrap instead of overflowing the column edge.
local function break_long(el)
    local s = el.text
    if #s > 10 and (s:find("/") or s:find("%.") or s:find("@")) then
        local parts, buf = {}, ""
        for i = 1, #s do
            local c = s:sub(i, i)
            buf = buf .. c
            if c == "/" or c == "." or c == "-" or c == "_" or c == "@" then
                parts[#parts + 1] = pandoc.Str(buf)
                parts[#parts + 1] = pandoc.RawInline("latex", "\\allowbreak{}")
                buf = ""
            end
        end
        if #buf > 0 then parts[#parts + 1] = pandoc.Str(buf) end
        return parts
    end
    return nil
end

-- Render a list of blocks (a cell's contents) to a LaTeX string.
local function cell_latex(blocks)
    local walked = pandoc.walk_block(pandoc.Div(blocks), { Str = break_long }).content
    local s = pandoc.write(pandoc.Pandoc(walked), "latex")
    s = s:gsub("%s+$", ""):gsub("^%s+", "")
    s = s:gsub("\n\n+", "\\newline ")  -- collapse hard block breaks
    s = s:gsub("\n", " ")
    return s
end

local function cell_len(cell)
    return #stringify(cell.contents or cell)
end

-- Collect header, body, and foot rows separately from the modern Table AST.
-- Foot rows must NOT join the body: they render as a distinct footer, not as
-- ordinary zebra-striped data rows.
local function collect_rows(tbl)
    local header_rows, body_rows, foot_rows = {}, {}, {}
    for _, row in ipairs(tbl.head.rows or {}) do
        header_rows[#header_rows + 1] = row.cells
    end
    for _, body in ipairs(tbl.bodies or {}) do
        for _, row in ipairs(body.head or {}) do
            header_rows[#header_rows + 1] = row.cells
        end
        for _, row in ipairs(body.body or {}) do
            body_rows[#body_rows + 1] = row.cells
        end
    end
    if tbl.foot then
        for _, row in ipairs(tbl.foot.rows or {}) do
            foot_rows[#foot_rows + 1] = row.cells
        end
    end
    return header_rows, body_rows, foot_rows
end

-- Content-weighted column widths (softened, clamped, normalized to ncols).
local function column_weights(ncols, header_rows, body_rows)
    local raw = {}
    for j = 1, ncols do raw[j] = 6 end
    local function scan(rows)
        for _, cells in ipairs(rows) do
            for j = 1, ncols do
                if cells[j] then
                    local l = cell_len(cells[j])
                    if l > raw[j] then raw[j] = l end
                end
            end
        end
    end
    scan(header_rows)
    scan(body_rows)
    local weights, total = {}, 0
    for j = 1, ncols do
        local w = raw[j] ^ 0.72          -- soften extremes
        if w < 2.2 then w = 2.2 end
        if w > 12 then w = 12 end
        weights[j] = w
        total = total + w
    end
    for j = 1, ncols do
        weights[j] = weights[j] * ncols / total
    end
    return weights
end

-- siunitx table-format for a numeric column, derived from its body cells:
-- the max count of integer digits and of decimal digits actually present, so
-- the S column reserves only the width it needs. Commas/spaces/currency symbols
-- are ignored when measuring. Defaults to "3.2" when a column has no parseable
-- number (keeps a sane width rather than collapsing).
local function numeric_format(body_rows, col)
    local max_int, max_dec, seen = 1, 0, false
    for _, cells in ipairs(body_rows) do
        local cell = cells[col]
        if cell then
            local s = stringify(cell.contents or cell)
            -- strip grouping and non-numeric decoration, keep digits and the point
            local num = s:gsub("[,%s]", ""):match("%d[%d%.]*")
            if num then
                seen = true
                local int_part, dec_part = num:match("^(%d*)%.?(%d*)$")
                int_part = int_part or ""
                dec_part = dec_part or ""
                if #int_part > max_int then max_int = #int_part end
                if #dec_part > max_dec then max_dec = #dec_part end
            end
        end
    end
    if not seen then return "3.2" end
    if max_dec == 0 then
        return tostring(max_int)          -- integer column
    end
    return max_int .. "." .. max_dec
end

-- One wrapping X column per Pandoc alignment: right -> W, centre -> Z,
-- left/default -> Y. colspecs always has exactly ncols entries (one alignment
-- each) so this is immune to cell spans; only the mapping matters here.
local function colspec(tbl, weights, numeric_cols, body_rows)
    local parts = {}
    for j, cs in ipairs(tbl.colspecs) do
        local align = cs[1]
        local w = string.format("%.3f", weights[j])
        if numeric_cols and numeric_cols[j] then
            -- Decimal-aligned numeric column (siunitx S, else right-aligned X).
            -- N takes {weight}{table-format}; format sized from the column body.
            local fmt = numeric_format(body_rows or {}, j)
            parts[#parts + 1] = "N{" .. w .. "}{" .. fmt .. "}"
        elseif align == "AlignRight" then
            parts[#parts + 1] = "W{" .. w .. "}"
        elseif align == "AlignCenter" then
            parts[#parts + 1] = "Z{" .. w .. "}"
        else
            parts[#parts + 1] = "Y{" .. w .. "}"
        end
    end
    return table.concat(parts)
end

-- LaTeX column letter for a \multicolumn spanning cell (fixed, non-wrapping;
-- \multicolumn across X columns must target l/c/r, never X).
local function multicolumn_align(align)
    if align == "AlignRight" then return "r" end
    if align == "AlignCenter" then return "c" end
    return "l"
end

-- Render one row as a grid-walk. Pandoc omits cells that are covered by a
-- spanning neighbour, so positional indexing corrupts the & count; instead we
-- walk output columns 1..ncols against a column cursor, honouring col_span
-- (\multicolumn) and carrying row_span coverage across rows via `pending`
-- (a per-section map: column -> remaining rows to skip).
-- `numeric_cols` (optional set of output-column indices) marks siunitx S
-- columns. `text_in_numeric` forces any cell landing in such a column to be
-- brace-wrapped ({txt}) so siunitx treats it as text rather than a number —
-- used for header/foot rows and any wrapped (label) cell. Body number cells
-- pass through bare so S can align them on the decimal point.
local function render_row(cells, ncols, wrap, keep_with_next, pending, numeric_cols, text_in_numeric)
    local out = {}
    local j = 1   -- output column cursor
    local ci = 1  -- index into this row's (possibly short) cell list
    while j <= ncols do
        if pending[j] and pending[j] > 0 then
            -- covered by a row_span originating above: emit a placeholder so
            -- the following columns stay aligned, and count it down.
            out[#out + 1] = (numeric_cols and numeric_cols[j]) and "{}" or ""
            pending[j] = pending[j] - 1
            j = j + 1
        else
            local cell = cells[ci]
            ci = ci + 1
            if not cell then
                out[#out + 1] = (numeric_cols and numeric_cols[j]) and "{}" or ""   -- pad
                j = j + 1
            else
                local cspan = cell.col_span or 1
                local rspan = cell.row_span or 1
                if cspan < 1 then cspan = 1 end
                if rspan < 1 then rspan = 1 end
                if j + cspan - 1 > ncols then cspan = ncols - j + 1 end
                local txt = cell_latex(cell.contents)
                txt = wrap and wrap(txt) or txt
                if cspan > 1 then
                    -- A spanning cell is emitted through \multicolumn with a
                    -- fixed non-S target, so it never confuses an S column.
                    out[#out + 1] = "\\multicolumn{" .. cspan .. "}{"
                        .. multicolumn_align(cell.alignment) .. "}{" .. txt .. "}"
                elseif numeric_cols and numeric_cols[j] then
                    -- Single-column cell in a numeric column: brace-wrap text
                    -- (headers/foot/labels) so S treats it as text; let body
                    -- numbers through bare for decimal alignment. An empty cell
                    -- becomes {} so S does not choke on a blank number.
                    if text_in_numeric then
                        out[#out + 1] = "{" .. txt .. "}"
                    elseif txt == "" then
                        out[#out + 1] = "{}"
                    else
                        out[#out + 1] = txt
                    end
                else
                    out[#out + 1] = txt
                end
                if rspan > 1 then
                    -- reserve the covered columns for the next (rspan-1) rows.
                    for k = j, j + cspan - 1 do pending[k] = rspan - 1 end
                end
                j = j + cspan
            end
        end
    end
    return table.concat(out, " & ") .. (keep_with_next and " \\\\*" or " \\\\")
end

-- Any cell with row_span > 1? tabularx cannot vertically merge without
-- multirow (not loaded), so we warn once per table and keep placeholder
-- accounting so no column shifts and no content is lost.
local function has_row_span(rows)
    for _, cells in ipairs(rows) do
        for _, cell in ipairs(cells) do
            if (cell.row_span or 1) > 1 then return true end
        end
    end
    return false
end

local function row_line_estimate(cells, ncols, weights, full_width_chars)
    local max_lines = 1
    for j = 1, ncols do
        local weight = weights[j] or 1
        local capacity = math.floor((full_width_chars * weight / ncols) + 0.5)
        if capacity < 7 then capacity = 7 end
        local len = cells[j] and cell_len(cells[j]) or 0
        local lines = math.ceil(len / capacity)
        if lines > max_lines then max_lines = lines end
    end
    return max_lines
end

local function table_profile(ncols, header_rows, body_rows)
    local longest = 0
    local row_sum_max = 0
    local function scan(rows)
        for _, cells in ipairs(rows) do
            local row_sum = 0
            for j = 1, ncols do
                local len = cells[j] and cell_len(cells[j]) or 0
                row_sum = row_sum + len
                if len > longest then longest = len end
            end
            if row_sum > row_sum_max then row_sum_max = row_sum end
        end
    end
    scan(header_rows)
    scan(body_rows)
    return longest, row_sum_max
end

local function table_span(width_override, ncols, nrows, longest, row_sum_max)
    if width_override == "text" or width_override == "full" then
        return width_override
    end
    if ncols <= 3 and nrows <= 8 and longest <= 44 and row_sum_max <= 108 then
        return "text"
    end
    return "full"
end

local function width_chars_for(span)
    if span == "text" then return 74 end
    return 108
end

local function width_latex_for(span)
    if span == "text" then return "\\textwidth" end
    return "\\ncfullwidth"
end

local function table_height_estimate(ncols, header_rows, body_rows, weights, full_width_chars)
    local lines = 2.5
    for _, cells in ipairs(header_rows) do
        lines = lines + row_line_estimate(cells, ncols, weights, full_width_chars) + 0.4
    end
    for _, cells in ipairs(body_rows) do
        lines = lines + row_line_estimate(cells, ncols, weights, full_width_chars) + 0.25
    end
    if ncols >= 7 then lines = lines + 2.5 end
    return 0.06 + lines * 0.021
end

local function should_break_table(ncols, estimate, span)
    if span == "text" then
        if ncols >= 3 then return estimate > 0.62 end
        return estimate > 0.68
    end
    if ncols >= 7 then return estimate > 0.58 end
    if ncols >= 5 then return estimate > 0.66 end
    return estimate > 0.74
end

local function short_intro_block(b)
    if not b or (b.t ~= "Para" and b.t ~= "Plain") then return false end
    local text = stringify(b)
    return #text > 0 and #text <= 460
end

local function pseudo_heading_block(b)
    if not b or (b.t ~= "Para" and b.t ~= "Plain") then return false end
    local text = stringify(b):gsub("%s+", " "):gsub("^%s+", ""):gsub("%s+$", "")
    if #text == 0 or #text > 140 then return false end
    if text:sub(-1) == ":" then return true end

    -- Bold-only lead labels are common in the source where a fourth-level
    -- heading would be too visually heavy, e.g. "Ready for more (...):".
    local content = b.content or {}
    local has_strong = false
    for _, inline in ipairs(content) do
        if inline.t == "Strong" then
            has_strong = true
        elseif inline.t ~= "Space" and inline.t ~= "SoftBreak" then
            return false
        end
    end
    return has_strong
end

local function collect_table_lead(out)
    local lead = {}
    local intro = nil

    if #out > 0 and short_intro_block(out[#out]) then
        intro = table.remove(out)
    end

    local headers = {}
    while #out > 0 and out[#out].t == "Header" and #headers < 2 do
        table.insert(headers, 1, table.remove(out))
    end

    if #headers == 0 then
        if intro and pseudo_heading_block(intro) then
            lead[#lead + 1] = intro
            return lead, 0, intro
        end
        if intro then out[#out + 1] = intro end
        return lead, 0, nil
    end

    for _, hd in ipairs(headers) do lead[#lead + 1] = hd end
    if intro then lead[#lead + 1] = intro end
    return lead, #headers, intro
end

-- Native caption text (plain), or nil. Pandoc exposes tbl.caption.long as a
-- list of blocks; figure-meta titles take precedence over this (resolved by
-- the caller). Phase-0 keeps it plain text, matching figure-meta titles.
local function native_caption_text(tbl)
    local long = tbl.caption and tbl.caption.long
    if not long or #long == 0 then return nil end
    local s = stringify(long)
    if s == "" then return nil end
    return s
end

local function build_table(tbl, width_override, variant, numeric_cols)
    variant = variant or "editorial"
    local operational = (variant == "operational")
    local ncols = #tbl.colspecs
    local header_rows, body_rows, foot_rows = collect_rows(tbl)
    local weights = column_weights(ncols, header_rows, body_rows)
    local spec = colspec(tbl, weights, numeric_cols, body_rows)
    local longest, row_sum_max = table_profile(ncols, header_rows, body_rows)
    local span = table_span(width_override, ncols, #body_rows, longest, row_sum_max)
    local target_width = width_latex_for(span)
    local estimate = table_height_estimate(
        ncols, header_rows, body_rows, weights, width_chars_for(span))
    local breakable = should_break_table(ncols, estimate, span)

    -- tabularx cannot vertically merge cells (multirow is not loaded); warn once
    -- per table so the loss of a visual merge is visible, then fall back to
    -- placeholder accounting that keeps every column and cell aligned.
    if has_row_span(header_rows) or has_row_span(body_rows) or has_row_span(foot_rows) then
        local id = tbl.attr and tbl.attr.identifier
        if id == "" then id = nil end
        local label = native_caption_text(tbl) or id or "(unnamed)"
        local warn = (pandoc.log and pandoc.log.warn)
            or function(m) io.stderr:write("[latex-table-layout] " .. m .. "\n") end
        warn("table '" .. label .. "' has vertical (row_span) merges; "
            .. "rendered as separate cells (no \\multirow).")
    end

    local L = {}
    local function push(s) L[#L + 1] = s end

    -- Internal cross-reference target for [link](#id). Emit BOTH the name-based
    -- (\hypertarget, paired with legacy \hyperlink) and label-based (\label,
    -- paired with native \hyperref links) anchors, so a native `[t](#tbl-id)`
    -- link resolves — the previous \hypertarget-only anchor left native links
    -- to a table's id undefined.
    if tbl.attr and tbl.attr.identifier and tbl.attr.identifier ~= "" then
        push("\\hypertarget{" .. tbl.attr.identifier .. "}{}\\label{" .. tbl.attr.identifier .. "}")
    end

    push("\\begingroup")
    push("\\footnotesize\\setlength{\\tabcolsep}{4.7pt}\\renewcommand{\\arraystretch}{1.18}")
    push("\\emergencystretch=1.5em\\relax")

    -- Width policy: a full-width table extends into the margin column, so the
    -- text box must widen to \ncfullwidth. Non-breaking (tabularx) does that
    -- with the `fullwidth` adjustwidth environment; a breakable longtable can't
    -- live inside a list, so it balances its own outer glue with a negative
    -- \LTright instead. Text-width tables need neither.
    local full = (span ~= "text")
    if breakable then
        if full then
            push("\\setlength{\\LTleft}{0pt}\\setlength{\\LTright}{-\\dimexpr\\marginparsep+\\marginparwidth\\relax}")
        else
            push("\\setlength{\\LTleft}{0pt}\\setlength{\\LTright}{0pt}")
        end
        push("\\begin{xltabular}{" .. target_width .. "}{" .. spec .. "}")
    else
        if full then push("\\begin{fullwidth}") end
        push("\\noindent\\begin{tabularx}{" .. target_width .. "}{" .. spec .. "}")
    end
    push("\\arrayrulecolor{ncRule}")

    -- Header. It repeats only for genuinely multi-page tables; one-page
    -- tabularx tables cannot show a duplicate continuation header.
    -- Variant: operational fills the header band and wraps cells in the white
    -- \ncheadcell; editorial uses booktabs rules only with a dark-label
    -- \ncheadcelled and no fill.
    local head_macro = operational and "\\ncheadcell" or "\\ncheadcelled"
    local hcells = {}
    local head_pending = {}
    for _, cells in ipairs(header_rows) do
        hcells[#hcells + 1] = render_row(cells, ncols,
            function(t) return head_macro .. "{" .. t .. "}" end, false, head_pending,
            numeric_cols, true)   -- header labels are text in a numeric column
    end
    push("\\toprule")
    if operational then
        push("\\rowcolor{ncHeadBg}" .. table.concat(hcells, "\n"))
    else
        push(table.concat(hcells, "\n"))
    end
    push("\\midrule")
    if breakable then
        push("\\endfirsthead")
        push("\\endhead")
        push("\\bottomrule")
        push("\\endlastfoot")
    end

    -- Body. Operational stripes even rows (zebra); editorial leaves rows plain
    -- and relies on booktabs rules + spacing for legibility.
    local body_pending = {}
    for idx, cells in ipairs(body_rows) do
        local keep_with_next = breakable and idx == (#body_rows - 1)
        -- Body cells in a numeric column pass through bare (text_in_numeric=false)
        -- so siunitx aligns them on the decimal point.
        if operational and idx % 2 == 0 then
            push("\\rowcolor{ncRowShade}" .. render_row(cells, ncols, nil, keep_with_next, body_pending, numeric_cols, false))
        else
            push(render_row(cells, ncols, nil, keep_with_next, body_pending, numeric_cols, false))
        end
    end

    -- foot: distinct footer (rule + bold, no zebra), never striped body rows.
    if #foot_rows > 0 then
        push("\\midrule")
        local foot_pending = {}
        for _, cells in ipairs(foot_rows) do
            push(render_row(cells, ncols,
                function(t) return "\\textbf{" .. t .. "}" end, false, foot_pending,
                numeric_cols, true))   -- foot totals rendered as bold text
        end
    end

    if breakable then
        push("\\end{xltabular}")
    else
        push("\\bottomrule")
        push("\\end{tabularx}")
        if full then push("\\end{fullwidth}") end
    end
    push("\\endgroup")

    return table.concat(L, "\n"), #body_rows, estimate, breakable, span
end

-- Block-level pass so a table can carry the heading immediately above it onto
-- the same page (mirrors the diagram filter) and consume an explicit
-- `.figure-meta` block after it. A needspace sized to the table keeps a table
-- that fits from spilling and repeating its header row; a table that is too
-- tall to fit is allowed to span (header repeat is correct there).
function Pandoc(doc)
    local out = {}
    local blocks = doc.blocks
    local i = 1
    while i <= #blocks do
        local b = blocks[i]
        if b.t == "Table" then
            local meta = nil
            if is_figure_meta(blocks[i + 1]) then
                meta = figure_meta(blocks[i + 1])
                i = i + 1
                warn_once("figure-meta",
                    "deprecated `::: {.figure-meta}` after a table — put width/title on "
                    .. "the native table caption instead: `: Title. {#tbl-id width=\"full\"}`. "
                    .. "See docs/CONVENTIONS.md.")
            end
            -- Width precedence: native table attribute, else legacy figure-meta.
            local width_override = native_width(b) or (meta and meta.width) or nil
            -- Variant: per-table attribute, else the editorial default.
            local variant = native_variant(b) or "editorial"
            -- Numeric columns: opt-in set of 1-based indices, else nil.
            local numeric_cols = native_numeric(b, #b.colspecs)
            local latex, nrows, estimate, breakable, span =
                build_table(b, width_override, variant, numeric_cols)
            local lead, header_count, intro = collect_table_lead(out)
            -- Title precedence: explicit figure-meta title, else the native
            -- Pandoc table caption, else none.
            local title = (meta and meta.title) or native_caption_text(b)
            local note = meta and meta.note or nil
            local explanation = meta and meta.body or nil

            -- Keep a heading/short intro/table opening together. Non-breaking
            -- tables reserve the estimated full table; long xltabular tables
            -- reserve only the heading, intro, header row, and first body rows.
            local lead_need = 0.06 * header_count
            if intro then lead_need = lead_need + 0.07 end
            if title or note then lead_need = lead_need + 0.06 end
            if explanation then lead_need = lead_need + 0.04 end
            local need
            if breakable then
                need = 0.22 + lead_need
                if nrows <= 3 then need = need + nrows * 0.035 end
                if need > 0.58 then need = 0.58 end
            else
                need = estimate + lead_need
                if span == "text" and need < 0.20 then need = 0.20 end
                if span ~= "text" and need < 0.26 then need = 0.26 end
                if need > 0.86 then need = 0.86 end
            end
            out[#out + 1] = pandoc.RawBlock("latex",
                "\\needspace{" .. string.format("%.2f", need) .. "\\textheight}")
            for _, block in ipairs(lead) do out[#out + 1] = block end
            local heading = figure_title(title, note, "Table")
            if heading then out[#out + 1] = heading end
            out[#out + 1] = pandoc.RawBlock("latex", latex)
            local expl = figure_explanation(explanation)
            if expl then out[#out + 1] = expl end
        else
            out[#out + 1] = b
        end
        i = i + 1
    end
    doc.blocks = out
    return doc
end
