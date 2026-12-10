---
pr: 2962
branch: feat/2954-camera-facing-cones
verdict: approve-with-nits
---
# Review: PR #2962, camera facing cones, camera pin and card (#2954)

**Checked against the rules**
- No fabricated data: the cone bearings are DeFlock's mapped directions. A camera with no direction gets no cone and the card says "Direction not mapped". The cone's reach and width are a drawing, and the map key says so.
- UX simple first: plain words up front ("Faces south"), with the degrees in grey under them. The cones appear only at street zoom, in the layer's one colour; no teal, so they aren't read as a for/against colour.
- Data: the column is transformed in dbt (`facing_degrees`), the contract is enforced, the range test passes and the ODCS contract is regenerated. Local build: 146,250 of 148,125 cameras have a direction, 10,044 face several ways.
- Legend: every shape drawn (pin, group bubble, cone) is in `CAMERA_KEY`.
- Docs: `deflock-alpr-cameras.md` is updated.
- Privacy: cameras are public infrastructure and no person is named. The Street View link only links out; nothing is fetched from Google.

**Checked in a browser** (branch API on 8011, site on 5181): cones point true at street level in Birmingham. The card shows the facing, place and listing date, and a working Street View link. A card that opened at the edge closed when the pan redrew the layer; that is fixed in 59a333f, and the card now stays open.

**Nits**
- A north-facing cone is partly hidden under its teardrop pin, whose head sits above the point.
- `CameraLayerFrame.tsx` exports a constant alongside a component; this react-refresh warning was already there.

No blocking findings.
