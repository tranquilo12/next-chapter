-- mermaid-to-pdf.lua
-- Render ```mermaid blocks or pre-rendered asset diagrams and place them legibly.
--   * --pdfFit crops the PDF to the diagram; a shared theme config gives
--     high-contrast, on-brand colours (cache key includes the config)
--   * block-level pass so a diagram can be bound to the heading before it and
--     an explicit `.figure-meta` block after it
--   * diagrams are scaled to FILL the available box (upscaling the vector PDF
--     if needed), so they are as large/legible as the layout allows
--   * layout is per-diagram: ```{.mermaid layout=landscape} forces a landscape
--     page with real PDF page rotation; default/portrait flows inline and is
--     width-filled, so it never forces a blank page and its caption follows
--     naturally. Undirected diagrams auto-pick landscape only past aspect 4.5.
if FORMAT ~= "latex" then
    return {}
end

local stringify = pandoc.utils.stringify
local sep = package.config:sub(1, 1)
local asset_dir = os.getenv("NC_MERMAID_ASSET_DIR") or "build/pdf-assets"
local config_path = os.getenv("NC_MERMAID_CONFIG")
local no_render = os.getenv("NC_MERMAID_NO_RENDER")
local FLAGS = "pdfFit;transparent;v2"

local AUTO_LANDSCAPE_ASPECT = 4.5
local FULLW_PT = 475.0
local TEXTH_PT = 648.0
local PORTRAIT_MAXH_FRAC = 0.92
local PORTRAIT_CAPTION_MAXH_FRAC = 0.82
local PORTRAIT_NEEDSPACE_CAP = 0.58
local LANDSCAPE_MAXH_FRAC = 0.80
local LANDSCAPE_CAPTION_MAXH_FRAC = 0.72
local PORTRAIT_INIT = '%%{init: {"themeVariables": {"fontSize": "28px"}, "flowchart": {"padding": 20, "nodeSpacing": 42, "rankSpacing": 34, "htmlLabels": true}}}%%'
local TALL_PORTRAIT_INIT = '%%{init: {"themeVariables": {"fontSize": "36px"}, "flowchart": {"padding": 8, "nodeSpacing": 18, "rankSpacing": 10, "htmlLabels": true}}}%%'

local function read_file(p)
    local f = io.open(p, "rb")
    if not f then return nil end
    local d = f:read("*a"); f:close(); return d
end

local config_data = (config_path and read_file(config_path)) or ""

local function is_mermaid(b)
    if b.t ~= "CodeBlock" then return false end
    for _, c in ipairs(b.classes) do
        if c == "mermaid" then return true end
    end
    return false
end

local function is_asset_diagram(b)
    if b.t ~= "CodeBlock" then return false end
    for _, c in ipairs(b.classes) do
        if c == "asset-diagram" then return true end
    end
    return false
end

local function ensure_dir() pandoc.pipe("mkdir", {"-p", asset_dir}, "") end

local function asset_path(text)
    local key = text .. "\0" .. config_data .. "\0" .. FLAGS
    return asset_dir .. sep .. "mermaid-" .. pandoc.utils.sha1(key) .. ".pdf"
end

local function exists(p)
    local f = io.open(p, "rb")
    if f then f:close(); return true end
    return false
end

local function pdf_wh(path)
    local d = read_file(path)
    if not d then return nil end
    local x0, y0, x1, y1 = d:match(
        "/MediaBox%s*%[%s*([%-%d%.]+)%s+([%-%d%.]+)%s+([%-%d%.]+)%s+([%-%d%.]+)%s*%]")
    if not x0 then return nil end
    return tonumber(x1) - tonumber(x0), tonumber(y1) - tonumber(y0)
end

local function pdfinfo_wh(path)
    local ok, out = pcall(pandoc.pipe, "pdfinfo", {path}, "")
    if not ok or not out then return nil end
    local w, h = out:match("Page size:%s+([%d%.]+)%s+x%s+([%d%.]+)%s+pts")
    if not w then return nil end
    return tonumber(w), tonumber(h)
end

local function diagram_wh(path)
    local w, h = pdf_wh(path)
    if w and h then return w, h end
    return pdfinfo_wh(path)
end

-- Flatten a freshly-rendered asset's text to vector paths (via gs), so the
-- combined report embeds only its real body fonts instead of one Arial subset
-- + one empty Type 3 space glyph per diagram. No-op if gs is missing. gs
-- preserves the MediaBox exactly, so the aspect/layout math below is unchanged.
local flatten_script = (function()
    local dir = os.getenv("NC_TOOLKIT_DIR")
    if dir and dir ~= "" then return dir .. sep .. "scripts" .. sep .. "flatten-pdf.sh" end
    return nil
end)()

local function flatten(path)
    if not flatten_script then return end
    pcall(pandoc.pipe, "bash", {flatten_script, path}, "")
end

local function render_text(text)
    ensure_dir()
    local out = asset_path(text)
    if not exists(out) and not no_render then
        local args = {"-i", "-", "-o", out, "-b", "transparent", "--pdfFit"}
        if config_path then
            args[#args + 1] = "-c"; args[#args + 1] = config_path
        end
        pandoc.pipe("mmdc", args, text)
        flatten(out)
    end
    return out
end

local function raw(s) return pandoc.RawBlock("latex", s) end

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
    return {
        title = title,
        note = note,
        body = body,
    }
end

local function figure_title(title, note, fallback)
    local shown = title
    if (not shown or shown == "") and note then shown = fallback end
    if not shown then return nil end
    if note and note ~= "" then
        return "\\ncfiguretitlewithnote{"
            .. latex_escape(note)
            .. "}{" .. latex_escape(shown) .. "}"
    end
    return "\\ncfiguretitle{" .. latex_escape(shown) .. "}"
end

local function figure_explanation(blocks)
    if not blocks or #blocks == 0 then return nil end
    return raw("\\begin{ncfigureexplanation}\n"
        .. blocks_latex(blocks)
        .. "\n\\end{ncfigureexplanation}")
end

local function is_tall_simple_flowchart(text)
    if text:find("flowchart%s+TD") or text:find("flowchart%s+TB") then
        return not text:find("subgraph")
    end
    return false
end

local function split_init(text)
    if text:sub(1, 7) == "%%{init" then
        local nl = text:find("\n", 1, true)
        if nl then
            return text:sub(1, nl - 1), text:sub(nl + 1)
        end
        return text, ""
    end
    return nil, text
end

local function reflow_flowchart(text, mode)
    if mode == "lr" and is_tall_simple_flowchart(text) then
        return text
            :gsub("flowchart%s+TD", "flowchart LR")
            :gsub("flowchart%s+TB", "flowchart LR")
            :gsub("<br%s*/>", " ")
    end
    return text
end

local function portrait_init_for(text)
    if is_tall_simple_flowchart(text) then return TALL_PORTRAIT_INIT end
    return PORTRAIT_INIT
end

local function portrait_tuned_text(block)
    local init, body = split_init(block.text)
    body = reflow_flowchart(body, attr_value(block, "reflow"))
    if init then
        if body == "" then return init end
        return init .. "\n" .. body
    end
    local fallback = portrait_init_for(body)
    if body == "" then return fallback end
    return fallback .. "\n" .. body
end

local function landscape_headers(headers)
    local out = {}
    for _, hd in ipairs(headers) do
        local text = latex_escape(stringify(hd))
        local id = hd.identifier or ""
        local anchor = ""
        if id ~= "" then anchor = "\\hypertarget{" .. id .. "}{}" end
        -- A section whose header is pulled onto the diagram page still needs its
        -- annotated-contents summary; story-style.lua deliberately skips desc for
        -- diagram-led sections, so we emit it here, right after the \section so
        -- the .toc ordering (entry then description) stays correct.
        local desc = hd.attributes and hd.attributes.desc
        local part = hd.attributes and hd.attributes.part
        if part and part ~= "" then
            out[#out + 1] = "\\addtocontents{toc}{\\protect\\nctocpart{" .. latex_escape(part) .. "}}"
        end
        if hd.level <= 2 then
            out[#out + 1] = anchor .. "\\section{" .. text .. "}\\vspace{0.02in}"
        else
            out[#out + 1] = anchor .. "\\noindent{\\sffamily\\large\\bfseries\\color{ncDark}\\textcolor{ncAccent}{\\rule[-0.12em]{2.6pt}{1.02em}}\\hspace{0.55em}" .. text .. "}\\par\\vspace{0.12in}"
        end
        if hd.level <= 2 and desc and desc ~= "" then
            out[#out + 1] = "\\addtocontents{toc}{\\protect\\nctocdescline{" .. latex_escape(desc) .. "}}"
        end
    end
    return table.concat(out, "\n")
end

-- fill the box; keepaspectratio lets a small vector diagram scale UP
local function portrait_img(path, max_frac)
    max_frac = max_frac or PORTRAIT_MAXH_FRAC
    return "\\par\\addvspace{8pt}\\begingroup\\centering"
        .. "\\ncfullbox{\\adjustbox{width=\\ncfullwidth,"
        .. " totalheight=" .. string.format("%.2f", max_frac) .. "\\textheight,"
        .. " keepaspectratio}{\\includegraphics{" .. path .. "}}}"
        .. "\\par\\endgroup\\addvspace{10pt}"
end

local function portrait_slice_count(w, h)
    -- Do not crop Mermaid PDFs geometrically. It can slice through boxes and
    -- repeat partially visible nodes across pages. If a diagram needs multiple
    -- pages, it should be split semantically in the source.
    return 1
end

local function portrait_slice_img(path, trim_bottom, trim_top, height_frac)
    return "\\par\\addvspace{8pt}\\begingroup\\centering"
        .. "\\ncfullbox{\\adjustbox{width=\\ncfullwidth,"
        .. " totalheight=" .. string.format("%.2f", height_frac) .. "\\textheight,"
        .. " keepaspectratio}{\\includegraphics[trim=0 "
        .. string.format("%.1f", trim_bottom) .. "bp 0 "
        .. string.format("%.1f", trim_top) .. "bp,clip]{" .. path .. "}}}"
        .. "\\par\\endgroup\\addvspace{10pt}"
end

local function portrait_sliced_img(path, w, h, slices, has_headers, max_frac)
    if slices <= 1 then return portrait_img(path, max_frac) end
    local parts = {}
    local seg = h / slices
    local overlap = h * 0.025
    for i = 1, slices do
        if i > 1 then parts[#parts + 1] = "\\clearpage" end
        local lower = h - (i * seg) - overlap
        local upper = h - ((i - 1) * seg) + overlap
        if lower < 0 then lower = 0 end
        if upper > h then upper = h end
        local trim_bottom = lower
        local trim_top = h - upper
        local height_frac = 0.88
        if i == 1 and has_headers then height_frac = 0.80 end
        parts[#parts + 1] = portrait_slice_img(path, trim_bottom, trim_top, height_frac)
    end
    return table.concat(parts, "\n")
end

local function landscape_img(path, max_frac)
    max_frac = max_frac or LANDSCAPE_MAXH_FRAC
    return "\\nclandscapediagram[" .. string.format("%.2f", max_frac) .. "\\textheight]"
        .. "{" .. path .. "}"
end

local function attr_frac(block, key, fallback)
    local v = attr_value(block, key)
    if not v or v == "" then return fallback end
    local n = tonumber(v)
    if not n then return fallback end
    return n
end

local function portrait_frac(w, h)
    local aspect = (w and h and h > 0) and (w / h) or 1.4
    local frac = FULLW_PT / (aspect * TEXTH_PT)  -- width-bound height fraction
    if frac > PORTRAIT_MAXH_FRAC then frac = PORTRAIT_MAXH_FRAC end
    return frac
end

function Pandoc(doc)
    local blocks = doc.blocks
    local out = {}
    local i = 1
    while i <= #blocks do
        local b = blocks[i]
        if is_mermaid(b) or is_asset_diagram(b) then
            local want = b.attributes and b.attributes.layout or nil
            local is_asset = is_asset_diagram(b)
            local diagram_text = b.text
            local path
            if is_asset then
                path = attr_value(b, "src") or attr_value(b, "path")
            else
                if want == "portrait" then diagram_text = portrait_tuned_text(b) end
                path = render_text(diagram_text)
            end
            local w, h = diagram_wh(path)
            local aspect = (w and h and h > 0) and (w / h) or 1.4

            local landscape
            if want == "landscape" then landscape = true
            elseif want == "portrait" then landscape = false
            else landscape = (aspect >= AUTO_LANDSCAPE_ASPECT) end

            if not is_asset and not landscape and want ~= "portrait" then
                diagram_text = portrait_tuned_text(b)
                path = render_text(diagram_text)
                w, h = diagram_wh(path)
                aspect = (w and h and h > 0) and (w / h) or aspect
            end

            -- heading(s) immediately before this diagram travel with it: the
            -- subsection, plus a section directly above it with no text in
            -- between (the "Section / Subsection / diagram" pattern), so the
            -- titles never strand on a near-empty page above the diagram.
            local headers = {}
            while #out > 0 and out[#out].t == "Header" and #headers < 2 do
                table.insert(headers, 1, table.remove(out))
            end

            local meta = nil
            if is_figure_meta(blocks[i + 1]) then
                meta = figure_meta(blocks[i + 1])
                i = i + 1
            end
            local title = (meta and meta.title) or attr_value(b, "title")
            local note = (meta and meta.note) or attr_value(b, "note")
            local explanation = meta and meta.body or nil

            if landscape then
                local parts = {}
                parts[#parts + 1] = "\\begin{nclandscapepage}"
                parts[#parts + 1] = landscape_headers(headers)
                local heading = figure_title(title or (note and "Figure"), nil, "Figure")
                if heading then parts[#parts + 1] = heading end
                if note and note ~= "" then
                    parts[#parts + 1] = "\\begin{nclandscapecaption}"
                    parts[#parts + 1] = latex_escape(note)
                    parts[#parts + 1] = "\\end{nclandscapecaption}"
                end
                local default_max = explanation and LANDSCAPE_CAPTION_MAXH_FRAC or LANDSCAPE_MAXH_FRAC
                parts[#parts + 1] = landscape_img(path, attr_frac(b, "maxh", default_max))
                if explanation then
                    parts[#parts + 1] = "\\begin{nclandscapecaption}"
                    parts[#parts + 1] = blocks_latex(explanation)
                    parts[#parts + 1] = "\\end{nclandscapecaption}"
                end
                parts[#parts + 1] = "\\end{nclandscapepage}"
                out[#out + 1] = raw(table.concat(parts, "\n"))
            else
                local slices = portrait_slice_count(w, h)
                local need = portrait_frac(w, h) + 0.06 * #headers + 0.05
                if slices > 1 then need = 0.72 end
                local need_cap = explanation and 0.72 or PORTRAIT_NEEDSPACE_CAP
                if title or note then need = need + 0.06 end
                if explanation then need = need + 0.08 end
                if slices == 1 and need > need_cap then need = need_cap end
                out[#out + 1] = raw("\\needspace{" .. string.format("%.2f", need) .. "\\textheight}")
                for _, hd in ipairs(headers) do out[#out + 1] = hd end
                local heading = figure_title(title, note, "Figure")
                if heading then out[#out + 1] = raw(heading) end
                local maxh = attr_frac(b, "maxh", explanation and PORTRAIT_CAPTION_MAXH_FRAC or PORTRAIT_MAXH_FRAC)
                out[#out + 1] = raw(portrait_sliced_img(path, w, h, slices, #headers > 0, maxh))
                local expl = figure_explanation(explanation)
                if expl then out[#out + 1] = expl end
            end
            i = i + 1
        else
            out[#out + 1] = b
            i = i + 1
        end
    end
    doc.blocks = out
    return doc
end
