class AgentWheel < Formula
  include Language::Python::Virtualenv

  desc "Learning loop for any AI agent: each repeated mistake gets a stronger fix"
  homepage "https://github.com/britexstudy-gif/wheel"
  url "https://github.com/britexstudy-gif/wheel/archive/refs/tags/v0.4.0.tar.gz"
  sha256 "405843960b060991af93ddc6851781c8bd364a06444f8741e8169570d3d490f7"
  license "MIT"
  head "https://github.com/britexstudy-gif/wheel.git", branch: "main"

  depends_on "python@3.13"

  def install
    virtualenv_install_with_resources
  end

  def caveats
    <<~EOS
      Add the skill to your AI agents with:
        wheel setup
    EOS
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/wheel --version")
  end
end
