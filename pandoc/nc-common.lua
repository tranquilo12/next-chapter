-- Shared helpers for the Next Chapter Pandoc filters.
local M = {}

function M.escape(s)
    local map = {
        ["\\"] = "\\textbackslash{}", ["{"] = "\\{", ["}"] = "\\}",
        ["$"] = "\\$", ["&"] = "\\&", ["#"] = "\\#", ["%"] = "\\%",
        ["_"] = "\\_", ["^"] = "\\textasciicircum{}", ["~"] = "\\textasciitilde{}",
    }
    return (s:gsub("[\\{}%$&#%%_%^~]", function(c) return map[c] end))
end

function M.warning_channel(prefix)
    local warned = {}
    return function(key, msg)
        if warned[key] then return end
        warned[key] = true
        if pandoc.log and pandoc.log.warn then
            pandoc.log.warn(msg)
        else
            io.stderr:write(prefix .. msg .. "\n")
        end
    end
end

function M.figure_image(fig)
    local img
    for _, blk in ipairs(fig.content) do
        pandoc.walk_block(blk, { Image = function(im) if not img then img = im end end })
    end
    return img
end

function M.is_native_diagram_figure(b)
    if b.t ~= "Figure" then return false end
    local img = M.figure_image(b)
    if not img then return false end
    local layout = img.attributes and img.attributes.layout
    if layout and layout ~= "" then return true end
    return img.src ~= nil and img.src:find("diagram%-assets") ~= nil
end

function M.attr_value(block, key)
    return block.attributes and block.attributes[key] or nil
end

function M.is_figure_meta(block)
    return block and block.t == "Div" and block.classes and block.classes:includes("figure-meta")
end

function M.figure_meta(block)
    if not M.is_figure_meta(block) then return nil end
    local body = block.content or {}
    if #body == 0 then body = nil end
    local title = M.attr_value(block, "title")
    if title == "" then title = nil end
    local note = M.attr_value(block, "note")
    if note == "" then note = nil end
    local width = M.attr_value(block, "width")
    if width == "" then width = nil end
    return { title = title, note = note, body = body, width = width }
end

function M.figure_title(title, note, fallback)
    local shown = title
    if (not shown or shown == "") and note then shown = fallback end
    if not shown then return nil end
    if note and note ~= "" then
        return "\\ncfiguretitlewithnote{" .. M.escape(note) .. "}{" .. M.escape(shown) .. "}"
    end
    return "\\ncfiguretitle{" .. M.escape(shown) .. "}"
end

function M.figure_title_block(title, note, fallback)
    local text = M.figure_title(title, note, fallback)
    if not text then return nil end
    return pandoc.RawBlock("latex", text)
end

function M.blocks_latex(blocks)
    return pandoc.write(pandoc.Pandoc(blocks), "latex"):gsub("%s+$", "")
end

function M.figure_explanation(blocks)
    if not blocks or #blocks == 0 then return nil end
    local text = M.blocks_latex(blocks)
    return pandoc.RawBlock("latex", "\\begin{ncfigureexplanation}\n" .. text
        .. "\n\\end{ncfigureexplanation}")
end

function M.heading_text(h, strip_number)
    if not strip_number then return pandoc.utils.stringify(h) end
    local ins = {}
    for _, x in ipairs(h.content) do ins[#ins + 1] = x end
    if ins[1] and ins[1].t == "Str" and ins[1].text:match("^%d+%.$") then
        table.remove(ins, 1)
        if ins[1] and ins[1].t == "Space" then table.remove(ins, 1) end
    end
    return pandoc.utils.stringify(ins)
end

return M
