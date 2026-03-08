# frozen_string_literal: true

require "jekyll"

module Jekyll
  module Tags
    class Bom < Liquid::Tag
      def initialize(tag_name, markup, tokens)
        super

        args = markup.split(" ")
        raise SyntaxError, "#{tag_name}: invalid tag markup: #{markup.inspect}" if args.size != 2

        @img = "https://cdn.cadacsv.com/sets/#{args[0]}/bom/#{args[1]}"
      end

      def render(_context)
        @img
      end

      Liquid::Template.register_tag("bom", self)
    end

    class Ca < Liquid::Tag
      def render(_context)
        "CaDA"
      end

      Liquid::Template.register_tag("ca", self)
    end

    class Cc < Liquid::Tag
      def render(context)
        site = context.registers[:site]
        %(<span class="text-mono fw-500">#{site.config["title"]}</span>)
      end

      Liquid::Template.register_tag("cc", self)
    end

    class Le < Liquid::Tag
      def render(_context)
        "Lego"
      end

      Liquid::Template.register_tag("le", self)
    end

    class Set < Liquid::Tag
      def render(context)
        set_num = Liquid::Template.parse(@markup.strip).render(context)
        unless set_num.match?(%r/^C\d{5}$/)
          Jekyll.logger.warn "invalid set num: #{set_num.inspect}"
        end
        %(<a href="/sets/#{set_num}">#{set_num}</a>)
      end

      Liquid::Template.register_tag("set", self)
    end

    class Piece < Liquid::Tag
      def render(context)
        piece_num = Liquid::Template.parse(@markup.strip).render(context)
        %(<a href="/pieces/#{piece_num}">#{piece_num}</a>)
      end

      Liquid::Template.register_tag("piece", self)
    end

    # 25% generation speed up when not using hard-coded {% seo %} tag. Note,
    # necessary fields (<title> etc.) are included in head_custom.html
    class Seo < Liquid::Tag
      def render(_context)
        ""
      end

      Liquid::Template.register_tag("seo", self)
    end
  end
end
