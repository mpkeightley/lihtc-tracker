// Add a verified pair of HUD GeoJSON files in data/hud-YEAR/ and one entry
// here. The latest configured year opens by default. See docs/AREA_PREVIEW.md.
window.areaReleases = {
  2027: {
    counts: {dda:3000, qct:14539},
    notice:"https://www.govinfo.gov/content/pkg/FR-2026-10-06/pdf/2026-20390.pdf#page=3",
    excludesQct:true,
    gaps:[{
      zip:"04429",
      title:"Gap in HUD’s Maine map",
      text:"HUD lists the Penobscot County portion of ZIP area 04429 as a DDA. Its map file omits that entry.",
      url:"https://www.huduser.gov/portal/Datasets/qct/DDA2027M.PDF#page=5"
    }]
  }
};
