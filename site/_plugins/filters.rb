# frozen_string_literal: true

require "jekyll"
require "set"

module Jekyll
  module CcFilters
    def parents(page)
      site  = @context.registers[:site]
      pages = site.pages

      parents = []
      visited = Set.new
      current_title = fetch_parent(page)

      loop do
        break if current_title.nil? || current_title.strip.empty?

        if visited.include?(current_title)
          Jekyll.logger.warn "parents filter:", "Circular ref via #{current_title.inspect} parent"
          break
        end

        visited.add(current_title)

        parent = pages.find { |p| p.data.fetch("title", nil) == current_title }

        if parent.nil?
          Jekyll.logger.warn "parents filter:", "Parent #{current_title.inspect} not found"
          break
        end

        parents.unshift(parent)
        current_title = fetch_parent(parent.data)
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

    def fetch_parent(data)
      parent = data.fetch("parent", nil)

      # Regular way takes forever to generate for all sets and pieces. So, since
      # we need the parents chain only for breadcrumbs, do it manually.
      if parent.nil?
        parent = case data.fetch("type", nil)
                 when "set"         then "Sets"
                 when "set_version" then "Set #{data["set"]["set_num"]}"
                 when "part"        then "Parts"
                 when "piece"       then "Pieces"
                 when "bom", "inventory"
                   "Set Version #{data["set"]["set_num"]}/#{data["set_version"]["version"]}"
                 end
      end

      parent
    end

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
