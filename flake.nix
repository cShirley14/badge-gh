{
  description = "NixOS Lifelog encounter derivations";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/c555305170f8bdcc9d420912c04cdf3d6d61d08c";

  outputs = { nixpkgs, ... }:
    let
      data = builtins.fromJSON (builtins.readFile ./nixos-lifelog-generations.json);
      systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
      forSystems = f: builtins.listToAttrs (map (system: {
        name = system;
        value = f system;
      }) systems);
      packagesFor = system:
        let
          pkgs = import nixpkgs { inherit system; };
          generations = builtins.listToAttrs (map (entry: {
            name = "gen-${toString entry.gen}";
            value = pkgs.writeTextFile {
              name = "lifelog-gen-${toString entry.gen}";
              text = builtins.toJSON {
                generation = entry.gen;
                inherit (entry) prefix tag;
                previous = if entry.parent == null then null
                  else "${builtins.getAttr "gen-${toString entry.parent}" generations}";
              };
            };
          }) data.generations);
        in generations // {
          default = if data.current == null then pkgs.writeText "lifelog-empty" "{}"
            else builtins.getAttr "gen-${toString data.current}" generations;
          badge-app = pkgs.runCommand "nixos-lifelog-badge-app" { } ''
            mkdir -p "$out"
            cp -R ${./badge/apps/nixos_lifelog}/. "$out/"
          '';
        };
    in {
      packages = forSystems packagesFor;
      devShells = forSystems (system: {
        default = (import nixpkgs { inherit system; }).mkShell {
          packages = [ (import nixpkgs { inherit system; }).python3 ];
        };
      });
    };
}
