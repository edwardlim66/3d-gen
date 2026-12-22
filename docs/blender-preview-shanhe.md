# Blender preview workflow for Shanhe characters

The character generator is a browser/Node application. Do not paste its TypeScript source into Blender.

## Run the modified generator on Windows

1. Install Node.js 20 or newer.
2. Download this branch as a ZIP from GitHub and extract it.
3. Open the extracted folder in File Explorer.
4. Click the address bar, type `cmd`, and press Enter.
5. Run:

```powershell
npm install
npm run dev
```

6. Open the local URL printed by Vite (usually http://localhost:5173).
7. In the character builder, choose the preset **山河守望·村长**.
8. Export the character as **GLB**.

## Open in Blender

1. Open Blender.
2. Choose File → Import → glTF 2.0 (.glb/.gltf).
3. Select the exported GLB.
4. Inspect the character from front, side and rear.

The current branch adds the preset, robe and topknot code. The actual render must still be checked in the browser and Blender; the new preset may need adjustments after the first visual inspection.
