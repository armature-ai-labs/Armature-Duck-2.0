# Model Provenance

`model.json` + `meshes.bin` were generated from Pollen Robotics'
[microduck_rl](https://github.com/pollen-robotics/microduck_rl) (2026-09-17 snapshot):
`src/mjlab_microduck/robot/microduck/robot_allcollisions.xml` and `assets/*.stl`. Changes made to the
shapes: only the external shells are kept, and vertices are stored as int16. The conversion was done by
[microduck-replica](https://github.com/fanhao375/microduck-replica).

`stills/*.webp` are pictures of the actions, rendered from the same 3D model.

## License

- The robot description (`.xml`) is Apache License 2.0.
- The 3D shapes are Copyright Pollen Robotics, licensed under
  [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): credit them, share changes under
  the same license, and **no commercial use**. See their
  [LICENSE-MODELS.md](https://github.com/pollen-robotics/microduck_rl/blob/main/LICENSE-MODELS.md).
  The converted shapes and the pictures here carry the same license.
