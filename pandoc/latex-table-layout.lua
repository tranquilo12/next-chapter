-- latex-table-layout.lua
-- Render pipe/grid tables as robust, auto-wrapping tables with an automatic
-- text-width/full-width policy. Fixes the previous zero-width column collapse:
-- every column is an auto-wrapping tabularx X column with content-weighted
-- widths, a coloured header band, zebra striping, booktabs rules, and
-- page-break support.
if FORMAT ~= "latex" then
    return {}
end

local stringify = pandoc.utils.stringify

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

-- Collect header rows and body rows from the modern Table AST.
local function collect_rows(tbl)
    local header_rows, body_rows = {}, {}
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
            body_rows[#body_rows + 1] = row.cells
        end
    end
    return header_rows, body_rows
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

local function colspec(tbl, weights)
    local parts = {}
    for j, cs in ipairs(tbl.colspecs) do
        local align = cs[1]
        local w = string.format("%.3f", weights[j])
        if align == "AlignCenter" or align == "AlignRight" then
            parts[#parts + 1] = "Z{" .. w .. "}"
        else
            parts[#parts + 1] = "Y{" .. w .. "}"
        end
    end
    return table.concat(parts)
end

local function render_row(cells, ncols, wrap, keep_with_next)
    local out = {}
    for j = 1, ncols do
        local txt = cells[j] and cell_latex(cells[j].contents) or ""
        out[j] = wrap and wrap(txt) or txt
    end
    return table.concat(out, " & ") .. (keep_with_next and " \\\\*" or " \\\\")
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

local function build_table(tbl, width_override)
    local ncols = #tbl.colspecs
    local header_rows, body_rows = collect_rows(tbl)
    local weights = column_weights(ncols, header_rows, body_rows)
    local spec = colspec(tbl, weights)
    local longest, row_sum_max = table_profile(ncols, header_rows, body_rows)
    local span = table_span(width_override, ncols, #body_rows, longest, row_sum_max)
    local target_width = width_latex_for(span)
    local estimate = table_height_estimate(
        ncols, header_rows, body_rows, weights, width_chars_for(span))
    local breakable = should_break_table(ncols, estimate, span)

    local L = {}
    local function push(s) L[#L + 1] = s end

    push("\\begingroup")
    push("\\footnotesize\\setlength{\\tabcolsep}{4.7pt}\\renewcommand{\\arraystretch}{1.18}")
    push("\\emergencystretch=1.5em\\hbadness=8000\\relax")
    if breakable then
        push("\\setlength{\\LTleft}{0pt}\\setlength{\\LTright}{0pt}")
        push("\\begin{xltabular}{" .. target_width .. "}{" .. spec .. "}")
    else
        push("\\noindent\\begin{tabularx}{" .. target_width .. "}{" .. spec .. "}")
    end
    push("\\arrayrulecolor{ncRule}")

    -- Header. It repeats only for genuinely multi-page tables; one-page
    -- tabularx tables cannot show a duplicate continuation header.
    local head_tex = {}
    head_tex[#head_tex + 1] = "\\rowcolor{ncHeadBg}"
    local hcells = {}
    for _, cells in ipairs(header_rows) do
        hcells[#hcells + 1] = render_row(cells, ncols,
            function(t) return "\\ncheadcell{" .. t .. "}" end)
    end
    push("\\toprule")
    push("\\rowcolor{ncHeadBg}" .. table.concat(hcells, "\n"))
    push("\\midrule")
    if breakable then
        push("\\endfirsthead")
        push("\\endhead")
        push("\\bottomrule")
        push("\\endlastfoot")
    end

    -- body with zebra striping
    for idx, cells in ipairs(body_rows) do
        local keep_with_next = breakable and idx == (#body_rows - 1)
        if idx % 2 == 0 then
            push("\\rowcolor{ncRowShade}" .. render_row(cells, ncols, nil, keep_with_next))
        else
            push(render_row(cells, ncols, nil, keep_with_next))
        end
    end

    if breakable then
        push("\\end{xltabular}")
    else
        push("\\bottomrule")
        push("\\end{tabularx}")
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
            end
            local latex, nrows, estimate, breakable, span = build_table(b, meta and meta.width or nil)
            local lead, header_count, intro = collect_table_lead(out)
            local title = meta and meta.title or nil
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
