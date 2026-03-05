# frozen_string_literal: true

require "jekyll"

module Jekyll
  class SetPageGenerator < Generator
    def generate(site)
      site.data["sets"].each do |set|
        # Jekyll.logger.error set
        site.pages << SetPage.new(site, set)
      end
    end
  end

  class SetPage < PageWithoutAFile
    # def initialize(site, set)
    #   @site = site
    #   @base = site.source
    #   @dir  = "sets/#{set['set_num']}/"
    #   @name = "index.html"

    #   self.process(@name)
    #   self.read_yaml(File.join(@base, "_layouts"), "set.html")
    #   self.data["set"] = set
    # #   self.data["version"] = version.to_s
    # end

    def initialize(site, set)
      super(site, site.source, "sets/#{set['set_num']}/", "index.html")

      self.data.merge!(set)
    end
  end
  # class VersionPageGenerator < Generator
  #   def generate(site)
  #     site.data["sets"].docs.each do |set|
  #       set_id = set.data["title"]
  #       versions = set.data["versions"]

  #       versions.each do |v|
  #         site.pages << VersionPage.new(site, set_id, v)
  #       end
  #     end
  #   end
  # end

  # class VersionPage < Page
  #   def initialize(site, set_id, version)
  #     @site = site
  #     @base = site.source
  #     @dir  = "sets/#{set_id}/#{version}"
  #     @name = "index.html"

  #     self.process(@name)
  #     self.read_yaml(File.join(@base, "_layouts"), "set_version.html")
  #     self.data["set"] = set_id
  #     self.data["version"] = version.to_s
  #   end
  # end
end
