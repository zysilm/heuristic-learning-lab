# Attribution

The Panda and Allegro assembly uses Stanford-TML/SafePBDS revision a15e85b735caa0d0f9af485bba241dfc2e9e0fa1, models/robot/panda_allegro_pbds.xml (MIT, SafePBDS.txt). HL Lab changed the mesh directory. At runtime scene.py changes the base pose, contact and actuator settings, joint limits, gravity and work surface. The corresponding meshes from external/mujoco_menagerie/panda_allegro/assets are installed unchanged (Apache 2.0, PandaAllegro.txt).

DexWriting by Daxo Robotics, revision 310689a72f3cc1e506493a8dbd1eab362c0f3aa5, Apache 2.0 (DexWriting.txt). HL Lab adapted the desk and paper layout, pen coordinates and ink deposition functions in dexcraft/scene.py. The new free marker has an 18 mm barrel.

The static target image rasterizes three glyphs from the DexWriting subset of Make Me a Hanzi, derived from Arphic PL KaitiM GB and PL UKai. Copyright 1999 Arphic Technology Co., Ltd. See Arphic.txt. On 2027-01-01 the glyphs were scaled, positioned on one sheet and rendered as grayscale strokes.

The three development rasters in examples/ were typeset with LXGW WenKai Lite using the same offline renderer as Playground. The workspace includes only the resulting grayscale images and cell boundaries, no font files or reference paths.
