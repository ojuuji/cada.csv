# frozen_string_literal: true

require "jekyll"

module Jekyll
  class NavigationGenerator < Generator
    def generate(site)
      site.data["nav"] = site.pages
        .select  { |page| page.data.key?("nav_parent") }
        .sort_by { |page| page.data["nav_order"] || Float::INFINITY }
        .map do |page|
          {
            "title"      => page.data["title"],
            "url"        => page.url,
            "nav_parent" => page.data["nav_parent"],
            "nav_order"  => page.data["nav_order"],
          }
        end
    end
  end

  class SetPageGenerator < Generator
    def generate(site)
      site.data["sets"].each do |set|
        site.pages << SetPage.new(site, set)
      end
    end
  end

  class SetPage < PageWithoutAFile
    def initialize(site, set)
      super(site, site.source, "sets/#{set["set_num"]}", "index.html")
      data["layout"] = "set"
      data["parent"] = "Sets"
      data["title"] = "Set #{set["set_num"]}"
      data["breadcrumb_title"] = set["set_num"]
      data["set"] = set
    end
  end

  class SetVersionPageGenerator < Generator
    def generate(site)
      site.data["sets"].each do |set|
        set["versions"].each do |version|
          site.pages << SetVersionPage.new(site, set, version)
          site.pages << InventoryCsv.new(site, set, version) unless version["inventory"].nil?
          site.pages << InventoryPage.new(site, set, version) unless version["inventory"].nil?
          site.pages << BomPage.new(site, set, version)
        end
      end
    end
  end

  class SetVersionPage < PageWithoutAFile
    def initialize(site, set, version)
      super(site, site.source, "sets/#{set["set_num"]}/#{version["version"]}", "index.html")
      data["layout"] = "set_version"
      data["parent"] = "Set #{set["set_num"]}"
      data["title"] = "Set Version #{set["set_num"]}/#{version["version"]}"
      data["breadcrumb_title"] = version["version"]
      data["set"] = set
      data["set_version"] = version
    end
  end

  class InventoryCsv < PageWithoutAFile
    def initialize(site, set, version)
      csv = "#{set["set_num"]}-#{version["version"]}.csv"
      super(site, site.source, "sets/#{set["set_num"]}/#{version["version"]}", csv)
      data["layout"] = "inventory_csv"
      data["inventory"] = version["inventory"]
    end
  end

  class InventoryPage < PageWithoutAFile
    def initialize(site, set, version)
      dir = "sets/#{set["set_num"]}/#{version["version"]}/inventory"
      super(site, site.source, dir, "index.html")
      data["layout"] = "inventory"
      data["parent"] = "Set Version #{set["set_num"]}/#{version["version"]}"
      data["title"] = "Set Version #{set["set_num"]}/#{version["version"]} Inventory"
      data["breadcrumb_title"] = "Inventory"
      data["inventory"] = version["inventory"]
      data["set"] = set
      data["set_version"] = version
    end
  end

  class BomPage < PageWithoutAFile
    def initialize(site, set, version)
      super(site, site.source, "sets/#{set["set_num"]}/#{version["version"]}/bom", "index.html")
      data["layout"] = "bom"
      data["parent"] = "Set Version #{set["set_num"]}/#{version["version"]}"
      data["title"] = "Set Version #{set["set_num"]}/#{version["version"]} BOM"
      data["breadcrumb_title"] = "BOM"
      data["set"] = set
      data["set_version"] = version
    end
  end

  class PiecePageGenerator < Generator
    def generate(site)
      site.data["pieces"].each do |piece|
        site.pages << PiecePage.new(site, piece)
        site.pages << PieceSubPage.new(site, piece, "Sets")
        site.pages << PieceSubPage.new(site, piece, "Set Versions")
        site.pages << PieceSubPage.new(site, piece, "Images") unless piece["images"].nil?
      end
    end
  end

  class PiecePage < PageWithoutAFile
    def initialize(site, piece)
      super(site, site.source, "pieces/#{piece["piece_num"]}", "index.html")
      data["layout"] = "piece"
      data["parent"] = "Pieces"
      data["title"] = "Piece #{piece["piece_num"]}"
      data["breadcrumb_title"] = piece["piece_num"]
      data["piece"] = piece
    end
  end

  class PieceSubPage < PageWithoutAFile
    def initialize(site, piece, name)
      slug = Jekyll::Utils.slugify(name)
      super(site, site.source, "pieces/#{piece["piece_num"]}/#{slug}", "index.html")
      data["layout"] = "piece/#{slug}"
      data["title"] = "Piece #{piece["piece_num"]} #{name}"
      data["breadcrumb_title"] = name
      data["piece"] = piece
    end
  end

  class PartPageGenerator < Generator
    def generate(site)
      site.data["parts"].each do |part|
        site.pages << PartPage.new(site, part)
      end
    end
  end

  class PartPage < PageWithoutAFile
    def initialize(site, part)
      super(site, site.source, "parts/#{part["part_num"]}", "index.html")
      data["layout"] = "part"
      data["parent"] = "Parts"
      data["title"] = "Part #{part["part_num"]}"
      data["breadcrumb_title"] = part["part_num"]
      data["part"] = part
    end
  end
end
