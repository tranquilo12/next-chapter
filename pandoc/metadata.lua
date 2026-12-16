package.path = (debug.getinfo(1, "S").source:match("^@(.*/)") or "./") .. "?.lua;" .. package.path
local common = require("nc-common")

-- metadata.lua
-- Inject Next Chapter document metadata into the LaTeX stream using a single pandoc
-- channel: this script adds the shared header include plus all metadata-based
-- macro overrides directly to header-includes.

local stringify = pandoc.utils.stringify

local function clean_scalar(value)
    if value == nil then
        return nil
    end
    local text = stringify(value)
    if text == nil then
        return nil
    end
    text = text:gsub("\r", "")
    text = text:gsub("^%s+", ""):gsub("%s+$", "")
    if text == "" then
        return nil
    end
    return text
end

local latex_escape = common.escape

local function script_dir()
    local source = debug.getinfo(1, "S").source
    local script_path = source:match("^@(.+)$")
    if not script_path then
        return ""
    end
    return script_path:gsub("/[^/]+$", "")
end

local HEADER_PATH = script_dir() .. "/pdf-header.tex"
-- The accessible profile injects a parallel, tagging-safe preamble subset
-- instead of the full production header (which loads tagging-incompatible
-- constructs — titlesec/tcolorbox/marginnote/fancyhdr — and luatex deps the
-- subset avoids). Selected in Meta() by build profile.
local HEADER_PATH_ACCESSIBLE = script_dir() .. "/pdf-header-accessible.tex"

local function compose_header(text)
    local path = script_dir() .. "/header/shared.tex"
    local file = assert(io.open(path, "r"), "metadata.lua: unable to read " .. path)
    local shared = file:read("*a")
    file:close()
    local blocks = {}
    for name, body in shared:gmatch("%% NC BLOCK ([%w_]+)\n(.-)%% NC END %1\n") do
        if blocks[name] then error("metadata.lua: duplicate header block " .. name) end
        blocks[name] = body
    end
    for name, body in shared:gmatch("%% NC INLINE ([%w_]+)\n(.-)\n%% NC END %1\n") do
        if blocks[name] then error("metadata.lua: duplicate header block " .. name) end
        blocks[name] = body
    end
    local function expand(name)
        if not blocks[name] then error("metadata.lua: missing header block " .. name) end
        return blocks[name]
    end
    text = text:gsub("%% NC INCLUDE ([%w_]+)\n", expand)
    return (text:gsub("@NC%(([%w_]+)%)@", expand))
end

local function inject_header_blocks(header_path)
    local header_file = io.open(header_path, "r")
    if not header_file then
        error("metadata.lua: unable to read header at " .. header_path)
    end

    local header_contents = compose_header(header_file:read("*a"))
    header_file:close()

    return {
        pandoc.RawBlock("tex", header_contents),
    }
end

local function append_definition(blocks, name, value, skip_escape)
    if value == nil or value == "" then
        return
    end
    local safe = value
    if not skip_escape then
        safe = latex_escape(value)
    end
    table.insert(blocks, pandoc.RawBlock("tex", "\\def\\" .. name .. "{" .. safe .. "}"))
end

local function meta_text_lines(value)
    if value == nil then
        return {}
    end
    if type(value) == "table" and value.t == "MetaList" then
        local out = {}
        for _, item in ipairs(value.c) do
            local text = clean_scalar(item)
            if text then
                table.insert(out, text)
            end
        end
        return out
    end
    if type(value) == "table" and value.t == nil then
        local out = {}
        for _, item in ipairs(value) do
            local text = clean_scalar(item)
            if text then
                table.insert(out, text)
            end
        end
        if #out > 0 then
            return out
        end
    end
    local text = clean_scalar(value)
    if not text then
        return {}
    end
    return { text }
end

local function meta_author_text(value)
    local names = meta_text_lines(value)
    if #names == 0 then
        return nil
    end
    for i, name in ipairs(names) do
        names[i] = latex_escape(name)
    end
    return table.concat(names, string.char(92, 92))
end

local function should_show_contents(value)
    local text = clean_scalar(value)
    if not text then
        return true
    end
    local normalized = text:lower():gsub("%s", "")
    if normalized == "" then
        return true
    end
    return not (normalized == "false" or normalized == "0" or normalized == "off" or normalized == "no")
end

local function env_profile()
    local raw = os.getenv("NC_PROFILE")
    if not raw then
        return "compatibility"
    end
    local profile = clean_scalar(raw)
    if not profile then
        return "compatibility"
    end
    profile = profile:lower():gsub("%s", "")
    if profile == "compatibility" or profile == "digital"
        or profile == "print" or profile == "accessible" then
        return profile
    end
    return "compatibility"
end

-- Optional paper override from the environment (build-pdf.sh --paper). Returns
-- a validated "a4"/"letter" or nil (nil = no override; caller falls back to the
-- front-matter `paper:` key, else letter). Unlike env_profile, an unset or
-- unrecognized value returns nil rather than a default, so front matter still
-- decides when no explicit override was passed.
local function env_paper()
    local raw = os.getenv("NC_PAPER")
    if not raw then
        return nil
    end
    local paper = clean_scalar(raw)
    if not paper then
        return nil
    end
    paper = paper:lower():gsub("%s", "")
    if paper == "a4" or paper == "letter" then
        return paper
    end
    return nil
end

function Meta(meta)
    if FORMAT ~= "latex" then
        return nil
    end

    -- Select the preamble by build profile: the accessible profile gets the
    -- tagging-safe subset; every other profile gets the full production header.
    local profile = env_profile()
    local header_path = HEADER_PATH
    if profile == "accessible" then
        header_path = HEADER_PATH_ACCESSIBLE
    end

    local blocks = inject_header_blocks(header_path)
    append_definition(blocks, "ncsubtitle", clean_scalar(meta.subtitle))
    local authors = meta_author_text(meta.author)
    local palette = common.selected_palette(meta)
    if (palette == "ledger-leaf" or palette == "saffron" or palette == "riso")
        and meta.author and pandoc.utils.type(meta.author) == "Inlines" then
        authors = latex_escape(stringify(meta.author))
    end
    if authors then
        append_definition(blocks, "ncauthor", authors, true)
    end
    append_definition(blocks, "nceyebrow", clean_scalar(meta.eyebrow))
    append_definition(blocks, "ncfooter", clean_scalar(meta.footer) or clean_scalar(meta.title))
    append_definition(blocks, "nccontentsintro", clean_scalar(meta.contentsintro))
    append_definition(blocks, "ncorganization", clean_scalar(meta.organization))
    append_definition(blocks, "ncdocnumber", clean_scalar(meta.docnumber))
    append_definition(blocks, "ncconfidential", clean_scalar(meta.confidential))
    append_definition(blocks, "nccontact", clean_scalar(meta.contact))
    append_definition(blocks, "ncprofile", profile, true)

    -- Accessible profile: turn on Pandoc's `pdfstandard` support so the STOCK
    -- LaTeX template emits `\DocumentMetadata{pdfstandard=...,tagging=on,xmp=true}`
    -- as the first source line, before \documentclass (verified: Pandoc 3.10
    -- places it there when this variable is set). This is the whole reason a
    -- template fork is unnecessary for tagging. Only the accessible profile sets
    -- it; every other profile leaves the document untagged and byte-identical.
    -- The explicit PDF/UA-2 target value is pinned here (ua-2 == PDF/UA-2).
    if profile == "accessible" and meta.pdfstandard == nil then
        meta.pdfstandard = pandoc.MetaString("ua-2")
    end

    if palette ~= "" then
        append_definition(blocks, "ncpalette", palette)
    end
    if palette == "ledger-leaf" then
        local dir = script_dir()
        if dir:sub(1, 1) ~= "/" then
            dir = pandoc.system.get_working_directory() .. "/" .. dir
        end
        local fontdir = dir .. "/fonts/"
        table.insert(blocks, pandoc.RawBlock("tex", "\\def\\ncfontdir{\\detokenize{" .. fontdir .. "}}"))
        table.insert(blocks, pandoc.RawBlock("tex", "\\def\\ncartdir{\\detokenize{" .. dir .. "/art/}}"))
        local art = (clean_scalar(os.getenv("NC_ART")) or clean_scalar(meta.art) or "none"):lower():gsub("%s", "")
        append_definition(blocks, "ncart", art)
        local artlayout = (meta.art or clean_scalar(os.getenv("NC_ART"))) and "on" or "off"
        append_definition(blocks, "ncartlayout", artlayout)
        local cover = (clean_scalar(meta["cover-plate"]) or "none"):lower():gsub("%s", "")
        append_definition(blocks, "nccoverplate", cover)
        table.insert(blocks, pandoc.RawBlock("tex", "\\ncledgerfonts"))
        -- Fill by rule (DOV-126b F4). story-style.lua has read the record and has
        -- checked its hashes. It sets the plan only for a good record, so a build with
        -- `fill: off`, with no record or with a stale record has no plan. The tagged
        -- header has no fill macros. The art-free build (art none) gets the plan too:
        -- the fill destinations stand in both builds, and only the drawings differ.
        -- A source with no `art` key has no art layout and no fill.
        local fill = meta["nc-fill"]
        if fill and profile ~= "accessible" and artlayout == "on" then
            append_definition(blocks, "ncfilltails", stringify(fill.tails), true)
            append_definition(blocks, "ncfillvines", stringify(fill.vines), true)
            append_definition(blocks, "ncfillpages", stringify(fill.pages), true)
        end
        local stages = meta["nc-stages"]
        if stages then
            local thread = {}
            for i, stage in ipairs(stages) do
                thread[#thread + 1] = "\\ncthreaditem{" .. i .. "}{"
                    .. latex_escape(stringify(stage.name)) .. "}{" .. latex_escape(stringify(stage.id)) .. "}"
            end
            append_definition(blocks, "ncthreadlist", table.concat(thread), true)
        end
    elseif palette == "saffron" or palette == "riso" then
        local dir = script_dir()
        if dir:sub(1, 1) ~= "/" then
            dir = pandoc.system.get_working_directory() .. "/" .. dir
        end
        local fontdir = dir .. "/fonts/"
        table.insert(blocks, pandoc.RawBlock("tex", "\\def\\ncfontdir{\\detokenize{" .. fontdir .. "}}"))
        table.insert(blocks, pandoc.RawBlock("tex", "\\def\\ncartdir{\\detokenize{" .. dir .. "/art/}}"))
        local art = (clean_scalar(os.getenv("NC_ART")) or clean_scalar(meta.art) or "none"):lower():gsub("%s", "")
        append_definition(blocks, "ncart", art)
        local cover = (clean_scalar(meta["cover-plate"]) or "none"):lower():gsub("%s", "")
        append_definition(blocks, "nccoverplate", cover)
        table.insert(blocks, pandoc.RawBlock("tex", palette == "riso" and "\\ncrisofonts" or "\\ncsaffronfonts"))
    end
    -- Paper resolution: an explicit NC_PAPER env override (set by
    -- build-pdf.sh --paper) wins over the front-matter `paper:` key, so QA can
    -- build one source at both paper sizes. Absent both, default to letter.
    local paper = env_paper() or clean_scalar(meta.paper)
    if paper then
        append_definition(blocks, "ncpaper", paper:lower():gsub("%s", ""), true)
    else
        -- Keep the LaTeX-side default (letter) explicit in metadata-only mode.
        append_definition(blocks, "ncpaper", "letter", true)
    end
    table.insert(blocks, pandoc.RawBlock("tex", "\\ncsetpapergeometry"))

    if not should_show_contents(meta.contents) then
        table.insert(blocks, pandoc.RawBlock("tex", "\\ncshowcontentsfalse"))
    end

    -- Preserve the print, tagged, reader and contents layouts. Never use an
    -- unchecked environment value as a TeX filename or command.
    local style = clean_scalar(os.getenv("NC_WRITING_STYLE"))
    if style and style ~= "horizon" and style ~= "index" then
        error("Invalid writing style. Use horizon or index.")
    end
    if style and profile == "digital" and palette == "riso"
        and not should_show_contents(meta.contents) and not common.is_reader_edition(meta) then
        local scene = clean_scalar(os.getenv("NC_WRITING_SCENE")) or "sunrise"
        local scenes = {sunrise=true, ember=true, ["blue-hour"]=true, ["mountain-mist"]=true}
        if style == "horizon" and not scenes[scene] then
            error("Invalid writing scene. Use sunrise, ember, blue-hour or mountain-mist.")
        end
        for _, part in ipairs({"colors", style, "title"}) do
            local path = script_dir() .. "/writing-" .. part .. ".tex"
            local file = assert(io.open(path, "r"))
            local text = file:read("*a")
            file:close()
            if part == "horizon" then
                text = text:gsub("@SCENE@", scene)
            end
            table.insert(blocks, pandoc.RawBlock("tex", text))
        end
    end

    -- Reader is an opt-in overlay for the two editorial palettes. The tagged
    -- header retains its own layout and does not load this untagged overlay.
    if common.is_reader_edition(meta) then
        local path = script_dir() .. "/reader-edition.tex"
        local file = assert(io.open(path, "r"), "metadata.lua: unable to read " .. path)
        table.insert(blocks, pandoc.RawBlock("tex", file:read("*a")))
        file:close()
        -- Margin art: story-style.lua has read the record and checked the source hash.
        -- It sets the calls only for a good record, so a stale record paints nothing.
        local margin = meta["nc-margin-art"]
        if margin then
            table.insert(blocks, pandoc.RawBlock("tex", stringify(margin)))
        end
    end

    local existing = meta["header-includes"]
    if existing then
        local out = {}
        if existing.t == "MetaList" then
            for _, item in ipairs(existing.c) do
                table.insert(out, item)
            end
        else
            table.insert(out, existing)
        end
        -- Inject overrides immediately after existing header blocks if present.
        local merged = {}
        for _, item in ipairs(out) do
            table.insert(merged, item)
        end
        for _, item in ipairs(blocks) do
            table.insert(merged, item)
        end
        meta["header-includes"] = pandoc.MetaList(merged)
    else
        meta["header-includes"] = pandoc.MetaList(blocks)
    end

    return meta
end
