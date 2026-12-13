# Dev shell for the Stealth & Cover mod (NeoForge 1.21.1). Enter with `nix-shell`,
# or run one command: nix-shell --run './gradlew build'
{ pkgs ? import <nixpkgs> {} }:

let
  # Native libs LWJGL dlopen()s at runtime for ./gradlew runClient
  runtimeLibs = with pkgs; [
    libGL
    glfw
    openal
    libpulseaudio
    mesa
    vulkan-loader
    flite            # narrator; avoids "libflite" errors in the log
    xorg.libX11
    xorg.libXcursor
    xorg.libXext
    xorg.libXi
    xorg.libXrandr
    xorg.libXxf86vm
  ];
in
pkgs.mkShell {
  buildInputs = with pkgs; [
    jdk21
    git
    jq
    python3          # art kit (tools/arte-kit) and pose checker; Gradle tasks verificarArte / verificarPoses
    nodejs_20        # MCP servers / npx mcp-remote bridges
    # blockbench     # uncomment if Blockbench Desktop isn't installed system-wide (needed for the Blockbench MCP)
  ] ++ runtimeLibs;

  shellHook = ''
    export JAVA_HOME="${pkgs.jdk21}"
    export LD_LIBRARY_PATH="${pkgs.lib.makeLibraryPath runtimeLibs}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  '';
}
