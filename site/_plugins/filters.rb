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
      parents = []
      visited = Set.new
      title = page.fetch("parent", nil)

      loop do
        break if title.nil? || title.strip.empty?
        raise ArgumentError, "circular ref at #{title.inspect}" if visited.include?(title)

        visited.add(title)

        parent = page(title)
        raise ArgumentError, "parent #{title.inspect} not found" if parent.nil?

        parents.unshift(parent)
        title = parent.data.fetch("parent", nil)
      end

      parents
    end

    private

    def page(title)
      @context.registers[:titles_cache] ||=
        @context.registers[:site].pages.each_with_object({}) do |item, hash|
          hash[item.data["title"]] = item if item.data.key?("title")
        end
      @context.registers[:titles_cache][title]
    end
  end

  Liquid::Template.register_filter(CcFilters)
end
