# Execute the generated formula's declaration and functional test in an isolated
# fixture prefix. This is not the Homebrew installer or a real tap.
require "pathname"
require "open3"
require "json"
class Formula
  class << self
    attr_accessor :selected_url, :selected_sha, :selected_version, :test_block
    def desc(*) end
    def homepage(*) end
    def license(*) end
    def version(v); self.selected_version=v end
    def url(v); self.selected_url=v end
    def sha256(v); self.selected_sha=v end
    def on_macos(&b); yield if ENV.fetch("FORMULA_OS")=="darwin" end
    def on_linux(&b); yield if ENV.fetch("FORMULA_OS")=="linux" end
    def on_arm(&b); yield if ENV.fetch("FORMULA_ARCH")=="arm64" end
    def on_intel(&b); yield if ENV.fetch("FORMULA_ARCH")=="amd64" end
    def test(&b); self.test_block=b end
  end
  def version; self.class.selected_version end
  def bin; Pathname.new(ENV.fetch("FORMULA_BIN")) end
  def pkgshare; Pathname.new(ENV.fetch("FORMULA_SHARE")) end
  def assert_match(want, actual); raise "formula test mismatch" unless actual.include?(want) end
  def shell_output(command); out,status=Open3.capture2e(command);raise "formula version failed" unless status.success?;out end
  def system(*args); raise "formula functional test failed" unless Kernel.system(*args.map(&:to_s)) end
end
load ARGV.fetch(0)
puts JSON.generate({url: Faultline.selected_url, sha256: Faultline.selected_sha, version: Faultline.selected_version})
if ENV["FORMULA_TEST"]=="1"
  Faultline.new.instance_exec(&Faultline.test_block)
  puts "Formula-declared functional test passed in isolated fixture harness"
end
