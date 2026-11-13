-- mermaid-to-pdf.lua
-- Normalise diagrams to a single internal spec, then place them per output format.
--
-- Inputs it recognises (all produce the same spec):
--   * a NATIVE figure whose image is a diagram asset — the semantic Phase-1 form:
--       ![explanation](docs/diagram-assets/x.pdf){#id alt="…" layout=… maxh=… title=… note=…}
--     (bracket text = explanation/caption; alt= = accessibility description).
--   * an ATTRIBUTED mermaid fence — id/caption/alt/layout/note carried on the fence:
--       ```{.mermaid #id layout=… title=… note=… caption="…" alt="…"}
--   * LEGACY, still supported with a deprecation warning:
--       ```{.asset-diagram src=X layout=L}` and a trailing `::: {.figure-meta}` block.
--
-- Outputs:
--   * LaTeX  — the existing landscape/portrait/needspace/heading-travel machinery
--              (a diagram bound to the heading before it; --pdfFit-cropped assets;
--              text flattened to vector paths for a clean font set).
--   * HTML   — a native pandoc.Figure(Image): mermaid rendered to SVG, an asset
--              swapped .pdf→.svg, caption + alt preserved so no content disappears.
--
-- A key Phase-1 fix: a diagram's id emits BOTH \hypertarget{id}{} and \label{id},
-- so name-based (\hyperlink, legacy) and label-based (\hyperref, native links)
-- cross-references both resolve to it.
local IS_HTML = (FORMAT == "html" or FORMAT == "html5" or FORMAT == "html4")
if FORMAT ~= "latex" and not IS_HTML then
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

-- ---------- Deprecation channel (visible in build stderr) --------------------
local function log_warn(msg)
    if pandoc.log and pandoc.log.warn then
        pandoc.log.warn(msg)
    else
        io.stderr:write("[nc/mermaid] " .. msg .. "\n")
    end
end
local warned = {}
local function warn_once(key, msg)
    if warned[key] then return end
    warned[key] = true
    log_warn(msg)
end

local function read_file(p)
    local f = io.open(p, "rb")
    if not f then return nil end
    local d = f:read("*a"); f:close(); return d
end

local config_data = (config_path and read_file(config_path)) or ""

-- string or nil (empty -> nil)
local function nz(s)
    if s == nil or s == "" then return nil end
    return s
end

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

-- A native figure counts as a diagram figure when its image points at a diagram
-- asset (a diagram-assets path) or explicitly carries a layout attribute. This
-- is deliberately narrow so it never hijacks an unrelated image figure.
local function figure_image(fig)
    local img
    for _, blk in ipairs(fig.content) do
        pandoc.walk_block(blk, { Image = function(im) if not img then img = im end end })
    end
    return img
end

local function is_diagram_src(src)
    return src ~= nil and src:find("diagram%-assets") ~= nil
end

local function is_native_diagram_figure(b)
    if b.t ~= "Figure" then return false end
    local img = figure_image(b)
    if not img then return false end
    if img.attributes and nz(img.attributes.layout) then return true end
    return is_diagram_src(img.src)
end

local function ensure_dir() pandoc.pipe("mkdir", {"-p", asset_dir}, "") end

local function asset_path(text)
    local key = text .. "\0" .. config_data .. "\0" .. FLAGS
    return asset_dir .. sep .. "mermaid-" .. pandoc.utils.sha1(key) .. ".pdf"
end

local function svg_asset_path(text)
    local key = text .. "\0" .. config_data .. "\0svg"
    return asset_dir .. sep .. "mermaid-" .. pandoc.utils.sha1(key) .. ".svg"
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

-- HTML preview render: mermaid -> SVG (no --pdfFit crop, no gs flatten; those
-- are PDF-only concerns). The SVG is inlined by pandoc's --embed-resources.
local function render_svg(text)
    ensure_dir()
    local out = svg_asset_path(text)
    if not exists(out) and not no_render then
        local args = {"-i", "-", "-o", out, "-b", "transparent"}
        if config_path then
            args[#args + 1] = "-c"; args[#args + 1] = config_path
        end
        pcall(pandoc.pipe, "mmdc", args, text)
    end
    return out
end

local function raw(s) return pandoc.RawBlock("latex", s) end

local function latex_escape(s)
    local map = {
        ["\\"] = "\\textbackslash{}", ["{"] = "\\{", ["}"] = "\\}",
        ["$"] = "\\$", ["&"] = "\\&", ["#"] = "\\#", ["%"] = "\\%",
        ["_"] = "\\_", ["^"] = "\\textasciicircum{}", ["~"] = "\\textasciitilde{}",
    }
    return (s:gsub("[\\{}%$&#%%_%^~]", function(c) return map[c] end))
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

-- Emit the diagram's accessibility description (the `alt=` text) as a
-- \ncdiagramalt{...} call placed right after the image. The header decides
-- what it means per profile: the production header defines it as a no-op (the
-- flattened diagram already shows its visible caption/explanation), while the
-- accessible header renders it as real tagged description text AND marks the
-- decorative flattened image as a PDF /Artifact — so a screen reader hears the
-- description instead of an untagged, un-alt'd image (a veraPDF failure). The
-- filter stays profile-agnostic; it always carries the alt through when present.
local function figure_alt(alt)
    if not alt or alt == "" then return nil end
    return "\\ncdiagramalt{" .. latex_escape(alt) .. "}"
end

local function figure_explanation(blocks)
    if not blocks or #blocks == 0 then return nil end
    return raw("\\begin{ncfigureexplanation}\n"
        .. blocks_latex(blocks)
        .. "\n\\end{ncfigureexplanation}")
end

-- Zero-width cross-reference anchor. Emits BOTH the name-based (\hypertarget,
-- paired with legacy \hyperlink) and label-based (\label, paired with native
-- \hyperref links) targets, so both link styles resolve during and after the
-- Phase-1 migration. Verified: no duplicate-destination warning.
local function anchor_latex(id)
    if not id or id == "" then return "" end
    -- \\label records the most recent anchor. Without \\phantomsection a native link
    -- opens the preceding section, which can be on an earlier page.
    return "\\phantomsection\\hypertarget{" .. id .. "}{}\\label{" .. id .. "}"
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

-- Portrait-tune a mermaid CodeBlock's text (font/spacing + optional reflow).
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
        -- Emit BOTH anchors for a pulled heading: \hypertarget for legacy
        -- \hyperlink, \label for native \hyperref links. This custom \section
        -- bypasses pandoc's automatic \label, so a native link to a
        -- diagram-led section's id would otherwise be undefined.
        local anchor = ""
        if id ~= "" then anchor = anchor_latex(id) end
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
        .. " keepaspectratio}{\\ncdiagramgraphic{" .. path .. "}}}"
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
        .. " keepaspectratio}{\\ncdiagramgraphic[trim=0 "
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

-- Parse a maxh string ("0.80") to a fraction, else fall back.
local function frac(v, fallback)
    if not v or v == "" then return fallback end
    local n = tonumber(v)
    if not n then return fallback end
    return n
end

local function portrait_frac(w, h)
    local aspect = (w and h and h > 0) and (w / h) or 1.4
    local frac_v = FULLW_PT / (aspect * TEXTH_PT)  -- width-bound height fraction
    if frac_v > PORTRAIT_MAXH_FRAC then frac_v = PORTRAIT_MAXH_FRAC end
    return frac_v
end

-- ---------- Normalise any recognised diagram block to a uniform spec ---------
-- spec = { kind="mermaid"|"asset", block=<mermaid CodeBlock or nil>, text=<mermaid
--          source or nil>, path=<asset path or nil>, id, layout, maxh_raw, title,
--          note, explanation=<list of blocks or nil>, alt, legacy=<bool> }
local function classify(b)
    if b.t == "Figure" and is_native_diagram_figure(b) then
        local img = figure_image(b)
        local a = img.attributes or {}
        local expl = b.caption and b.caption.long
        if expl and #expl == 0 then expl = nil end
        local alt = nil
        if img.caption and #img.caption > 0 then alt = stringify(img.caption) end
        return {
            kind = "asset", path = img.src, id = nz(b.identifier),
            layout = nz(a.layout), maxh_raw = nz(a.maxh),
            title = nz(a.title), note = nz(a.note),
            explanation = expl, alt = alt, legacy = false,
        }
    elseif is_mermaid(b) then
        local a = b.attributes or {}
        local expl = nil
        if nz(a.caption) then expl = pandoc.read(a.caption, "markdown").blocks end
        return {
            kind = "mermaid", block = b, text = b.text, id = nz(b.identifier),
            layout = nz(a.layout), maxh_raw = nz(a.maxh),
            title = nz(a.title), note = nz(a.note),
            explanation = expl, alt = nz(a.alt), legacy = false,
        }
    elseif is_asset_diagram(b) then
        local a = b.attributes or {}
        return {
            kind = "asset", path = nz(a.src) or nz(a.path), id = nz(b.identifier),
            layout = nz(a.layout), maxh_raw = nz(a.maxh),
            title = nz(a.title), note = nz(a.note),
            explanation = nil, alt = nz(a.alt), legacy = true,
        }
    end
    return nil
end

-- A native PDF and its SVG companion belong to the same source directory.
-- An existing root-relative report can still use its original working directory.
local function source_asset(path, html)
    if not path then error("A native diagram requires a path.") end
    local wanted = html and path:gsub("%.pdf$", ".svg") or path
    if path:match("^%a[%w+.-]*://") then return wanted end
    local dir = os.getenv("NC_SOURCE_DIR")
    if dir and not pandoc.path.is_absolute(path) then
        local primary = pandoc.path.join({dir, path})
        local companion = primary:gsub("%.pdf$", ".svg")
        if exists(primary) or exists(companion) then
            wanted = pandoc.path.join({dir, wanted})
        end
    end
    if not exists(wanted) then error("Required native diagram is missing: " .. wanted) end
    return wanted
end

-- ---------- HTML output: a native figure (content-complete preview) ----------
local function build_html_figure(spec)
    local src
    if spec.kind == "mermaid" then
        src = render_svg(spec.text)
    else
        src = source_asset(spec.path, true)
    end
    local alt = spec.alt or spec.title
    local alt_inlines = alt and { pandoc.Str(alt) } or {}
    local img = pandoc.Image(alt_inlines, src, "", pandoc.Attr("", { "nc-figure" }, {}))

    local cap = {}
    if spec.title then cap[#cap + 1] = pandoc.Plain({ pandoc.Strong({ pandoc.Str(spec.title) }) }) end
    if spec.note then cap[#cap + 1] = pandoc.Plain({ pandoc.Emph({ pandoc.Str(spec.note) }) }) end
    if spec.explanation then
        for _, bl in ipairs(spec.explanation) do cap[#cap + 1] = bl end
    end
    local caption = pandoc.Caption(cap)
    return pandoc.Figure({ pandoc.Plain({ img }) }, caption, pandoc.Attr(spec.id or "", { "nc-figure" }, {}))
end

-- ---------- Short introduction between a heading and its figure --------------
-- A heading, one short paragraph, and a figure form one unit. The limit matches
-- the table filter. Keep this unit together only while the figure stays legible:
-- native labels start near 10 pt, so a scale of 0.80 keeps them at 8 pt.
local SHORT_INTRO_CHARS = 460
local LEAD_MIN_SCALE = 0.80
local LEAD_MIN_KEEP = 0.85
local LANDSCAPE_TEXT_PT = 487.0   -- A4 is the shorter rotated page.
local PORTRAIT_LEAD_ROOM = 0.97   -- Letter is the shorter upright page.

local function is_toc_record(b)
    if not b or b.t ~= "RawBlock" or b.format ~= "latex" or not b.text then
        return false
    end
    local text = b.text:gsub("^%s+", ""):gsub("%s+$", "")
    return not text:find("\n", 1, true)
        and text:find("\\addtocontents{toc}", 1, true) == 1
end

local function short_intro(b)
    if not b or (b.t ~= "Para" and b.t ~= "Plain") then return false end
    local count = #stringify(b)
    return count > 0 and count <= SHORT_INTRO_CHARS
end

-- Return the index of the heading above a short introduction at the end of `out`.
local function intro_heading_index(out)
    if not short_intro(out[#out]) then return nil end
    local index = #out - 1
    while index > 0 and is_toc_record(out[index]) do index = index - 1 end
    if index > 0 and out[index].t == "Header" then return index end
    return nil
end

local function text_lines(blocks, per_line)
    local count = 0
    for _, block in ipairs(blocks or {}) do count = count + #stringify(block) end
    return math.ceil(count / per_line)
end

-- ---------- LaTeX output: existing landscape/portrait placement --------------
local function place_latex(spec, out)
    local want = spec.layout
    local is_asset = (spec.kind == "asset")
    local diagram_text = spec.text
    local path = is_asset and source_asset(spec.path, false) or spec.path

    if not is_asset then
        if want == "portrait" then diagram_text = portrait_tuned_text(spec.block) end
        path = render_text(diagram_text)
    end
    local w, h = diagram_wh(path)
    local aspect = (w and h and h > 0) and (w / h) or 1.4

    local landscape
    if want == "landscape" then landscape = true
    elseif want == "portrait" then landscape = false
    else landscape = (aspect >= AUTO_LANDSCAPE_ASPECT) end

    if not is_asset and not landscape and want ~= "portrait" then
        diagram_text = portrait_tuned_text(spec.block)
        path = render_text(diagram_text)
        w, h = diagram_wh(path)
        aspect = (w and h and h > 0) and (w / h) or aspect
    end

    -- heading(s) immediately before this diagram travel with it: the subsection,
    -- plus a section directly above it with no text in between (the "Section /
    -- Subsection / diagram" pattern), so the titles never strand on a near-empty
    -- page above the diagram.
    local headers = {}
    while #out > 0 and out[#out].t == "Header" and #headers < 2 do
        table.insert(headers, 1, table.remove(out))
    end

    local title = spec.title
    local note = spec.note
    local explanation = spec.explanation
    local anchor = anchor_latex(spec.id)

    -- Pull a short introduction and its heading onto a rotated page, or reserve
    -- room for all three on an upright page, if the figure stays legible.
    local lead_intro = nil
    local lead_header_index = (#headers == 0) and intro_heading_index(out) or nil
    local lead_maxh = nil
    local lead_need = nil
    if lead_header_index then
        local intro_block = out[#out]
        if landscape then
            local base = frac(spec.maxh_raw, explanation and LANDSCAPE_CAPTION_MAXH_FRAC or LANDSCAPE_MAXH_FRAC)
            -- The fixed 90 pt holds the heading, the gaps, and the page number.
            local room = (LANDSCAPE_TEXT_PT - 90
                - 14.5 * text_lines({ intro_block }, 125)
                - 13 * text_lines(explanation, 105)) / LANDSCAPE_TEXT_PT
            local scale = math.min(684 / (w or 684), math.min(base, room) * LANDSCAPE_TEXT_PT / (h or LANDSCAPE_TEXT_PT))
            if scale >= LEAD_MIN_SCALE then
                lead_intro = intro_block
                lead_maxh = math.min(base, room)
            end
        else
            local base = frac(spec.maxh_raw, explanation and PORTRAIT_CAPTION_MAXH_FRAC or PORTRAIT_MAXH_FRAC)
            local tall = math.min(portrait_frac(w, h), base)
            -- Heights in points, measured at final size. A numbered section heading
            -- takes 60 pt, a subsection 34 pt, and the figure's own gaps 18 pt.
            local heading_pt = (out[lead_header_index].level <= 2) and 60 or 34
            local lead = (heading_pt + 18 + 14.4 * text_lines({ intro_block }, 82)
                + 12.6 * text_lines(explanation, 110)) / TEXTH_PT
            local room = PORTRAIT_LEAD_ROOM - lead
            local scale = math.min(room, tall) * TEXTH_PT / (h or TEXTH_PT)
            -- A heading can end a full page. Do not shrink the figure far to avoid that.
            if portrait_slice_count(w, h) <= 1 and scale >= LEAD_MIN_SCALE
                and math.min(room, tall) / tall >= LEAD_MIN_KEEP then
                lead_maxh = math.min(base, room)
                lead_need = math.min(tall, room) + lead
                table.insert(out, lead_header_index, raw(
                    "\\needspace{" .. string.format("%.2f", lead_need) .. "\\textheight}"))
            end
        end
    end
    if lead_intro then
        table.remove(out)
        while #out > 0 and is_toc_record(out[#out]) do table.remove(out) end
        headers = { table.remove(out) }
        -- The heading's part record travels with it. landscape_headers writes it once.
        while #out > 0 and is_toc_record(out[#out]) do table.remove(out) end
    end

    if landscape then
        local parts = {}
        parts[#parts + 1] = "\\begin{nclandscapepage}"
        parts[#parts + 1] = landscape_headers(headers)
        if lead_intro then
            parts[#parts + 1] = blocks_latex({ lead_intro }) .. "\\par\\vspace{0.06in}"
        end
        if anchor ~= "" then parts[#parts + 1] = anchor end
        local heading = figure_title(title or (note and "Figure"), nil, "Figure")
        if heading then parts[#parts + 1] = heading end
        if note and note ~= "" then
            parts[#parts + 1] = "\\begin{nclandscapecaption}"
            parts[#parts + 1] = latex_escape(note)
            parts[#parts + 1] = "\\end{nclandscapecaption}"
        end
        local default_max = explanation and LANDSCAPE_CAPTION_MAXH_FRAC or LANDSCAPE_MAXH_FRAC
        parts[#parts + 1] = landscape_img(path, lead_maxh or frac(spec.maxh_raw, default_max))
        local altl = figure_alt(spec.alt)
        if altl then parts[#parts + 1] = altl end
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
        if not lead_need then
            out[#out + 1] = raw("\\needspace{" .. string.format("%.2f", need) .. "\\textheight}")
        end
        for _, hd in ipairs(headers) do out[#out + 1] = hd end
        local heading = figure_title(title, note, "Figure")
        if heading then out[#out + 1] = raw(heading) end
        local maxh = lead_maxh or frac(spec.maxh_raw, explanation and PORTRAIT_CAPTION_MAXH_FRAC or PORTRAIT_MAXH_FRAC)
        out[#out + 1] = raw(anchor .. portrait_sliced_img(path, w, h, slices, #headers > 0, maxh))
        local altp = figure_alt(spec.alt)
        if altp then out[#out + 1] = raw(altp) end
        local expl = figure_explanation(explanation)
        if expl then out[#out + 1] = expl end
    end
end

function Pandoc(doc)
    local blocks = doc.blocks
    local out = {}
    local i = 1
    while i <= #blocks do
        local b = blocks[i]
        local spec = classify(b)
        if spec then
            -- Consume a trailing legacy `::: {.figure-meta}` block (deprecated).
            if is_figure_meta(blocks[i + 1]) then
                local m = figure_meta(blocks[i + 1])
                i = i + 1
                spec.legacy = true
                spec.title = spec.title or m.title
                spec.note = spec.note or m.note
                spec.explanation = spec.explanation or m.body
                warn_once("figure-meta",
                    "deprecated `::: {.figure-meta}` block — move title/note/caption onto the "
                    .. "figure itself (native figure caption, or title=/note=/caption= on a "
                    .. "mermaid fence). See docs/CONVENTIONS.md.")
            end
            if spec.legacy and spec.kind == "asset" and spec.path and not is_native_diagram_figure(b) and b.t == "CodeBlock" then
                warn_once("asset-diagram",
                    "deprecated `.asset-diagram` fence — use a native figure "
                    .. "![explanation](src){#id alt=\"…\" layout=…}. See docs/CONVENTIONS.md.")
            end

            if IS_HTML then
                out[#out + 1] = build_html_figure(spec)
            else
                place_latex(spec, out)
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
