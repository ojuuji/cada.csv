# frozen_string_literal: true

require "jekyll"
require "pathname"
require "set"

module Jekyll
  module CcFilters
    def glob(pattern)
      site = @context.registers[:site]
      base = Pathname.new(site.source)

      base.glob(pattern).map { |f| f.relative_path_from(base).to_s }.sort!
    end

    def mtime(path)
      site = @context.registers[:site]
      path = site.in_source_dir(path)
      File.mtime(path)
    end

    def parents(page)
      pages = @context.registers[:site].pages
      parents = []
      visited = Set.new
      title = page.fetch("parent", nil)

      loop do
        break if title.nil? || title.strip.empty?
        raise ArgumentError, "circular ref at #{title.inspect}" if visited.include?(title)

        visited.add(title)

        parent = pages.find { |p| p.data.fetch("title", nil) == title }
        raise ArgumentError, "parent #{title.inspect} not found" if parent.nil?

        parents.unshift(parent)
        title = parent.data.fetch("parent", nil)
      end

      parents
    end

    def piece(piece_num, type = "img", size = "pv")
      case type
      when "img" then img(piece_num, size)
      else raise SyntaxError, "invalid type: #{type.inspect}"
      end
    end

    private

    def img(piece_num, size = "pv")
      piece = pieces[piece_num]
      piece.dig(*(size == "pv" ? %w(preview img) : ["img"]))
    end

    def pieces
      @pieces ||= begin
        site = @context.registers[:site]
        site.data["pieces"].each_with_object({}) { |item, hash| hash[item["piece_num"]] = item }
      end
    end
  end

  Liquid::Template.register_filter(CcFilters)
end
