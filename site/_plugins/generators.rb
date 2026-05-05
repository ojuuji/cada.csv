# frozen_string_literal: true

require "jekyll"

module Jekyll
  class CcPage < PageWithoutAFile
    def initialize(site, base, dir, name)
      super
      data["nav_exclude"] = true
      data["has_toc"] = false  # generation speed up
    end
  end

  class SetPageGenerator < Generator
    def generate(site)
      site.data["sets"].each do |set|
        site.pages << SetPage.new(site, set)
      end
    end
  end

  class SetPage < CcPage
    def initialize(site, set)
      super(site, site.source, "sets/#{set["set_num"]}", "index.html")
      data["layout"] = "set"
      data["type"] = "set"
      data["title"] = set["set_num"]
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

  class SetVersionPage < CcPage
    def initialize(site, set, version)
      super(site, site.source, "sets/#{set["set_num"]}/#{version["version"]}", "index.html")
      data["layout"] = "set_version"
      data["type"] = "set_version"
      data["title"] = "#{set["set_num"]}/#{version["version"]}"
      data["breadcrumb_title"] = version["version"]
      data["set"] = set
      data["set_version"] = version
    end
  end

  class InventoryCsv < CcPage
    def initialize(site, set, version)
      csv = "#{set["set_num"]}-#{version["version"]}.csv"
      super(site, site.source, "sets/#{set["set_num"]}/#{version["version"]}", csv)
      data["layout"] = "inventory_csv"
      data["type"] = "inventory_csv"
      data["inventory"] = version["inventory"]
    end
  end

  class InventoryPage < CcPage
    def initialize(site, set, version)
      dir = "sets/#{set["set_num"]}/#{version["version"]}/inventory"
      super(site, site.source, dir, "index.html")
      data["layout"] = "inventory"
      data["type"] = "inventory"
      data["title"] = "#{set["set_num"]}/#{version["version"]} - Inventory"
      data["breadcrumb_title"] = "inventory"
      data["inventory"] = version["inventory"]
      data["set"] = set
      data["set_version"] = version
    end
  end

  class BomPage < CcPage
    def initialize(site, set, version)
      super(site, site.source, "sets/#{set["set_num"]}/#{version["version"]}/bom", "index.html")
      data["layout"] = "bom"
      data["type"] = "bom"
      data["title"] = "#{set["set_num"]}/#{version["version"]} - BOM Pages"
      data["breadcrumb_title"] = "bom"
      data["set"] = set
      data["set_version"] = version
    end
  end

  class PiecePageGenerator < Generator
    def generate(site)
      site.data["pieces"].each do |piece|
        site.pages << PiecePage.new(site, piece)
      end
    end
  end

  class PiecePage < CcPage
    def initialize(site, piece)
      super(site, site.source, "pieces/#{piece["piece_num"]}", "index.html")
      data["layout"] = "piece"
      data["type"] = "piece"
      data["title"] = piece["piece_num"]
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

  class PartPage < CcPage
    def initialize(site, part)
      super(site, site.source, "parts/#{part["part_num"]}", "index.html")
      data["layout"] = "part"
      data["type"] = "part"
      data["title"] = part["part_num"]
      data["part"] = part
    end
  end
end
