export const CONFIG = {
  promptCount: 7,
  timerSeconds: 25,
  rarityExponent: 0.6,
  impactExponent: 1.0,
  repeatMultiplier: 0.5,
  epoch: "2026-12-20",
  storageKey: "treevia-v1",
  legacyStorageKey: "footprint-dive-v1",
  siteName: "Treevia",
};

export const CATEGORIES = [
  { id: "food", label: "Food", branch: "Food" },
  { id: "transport", label: "Transport", branch: "Transport" },
  { id: "home", label: "Home", branch: "Home" },
  { id: "shopping", label: "Shopping", branch: "Shopping" },
  { id: "waste", label: "Waste", branch: "Waste" },
  { id: "digital", label: "Digital", branch: "Digital" },
  { id: "wildcard", label: "Wildcard", branch: "Wildcard" },
];

export const TIERS = [
  { min: 0, max: 149, name: "Seedling", stage: "Sprout" },
  { min: 150, max: 299, name: "Sapling", stage: "Young tree" },
  { min: 300, max: 449, name: "Grove Keeper", stage: "Full canopy" },
  { min: 450, max: 599, name: "Old Growth", stage: "Large tree with roots" },
  { min: 600, max: 700, name: "Ancient Giant", stage: "Huge glowing tree" },
];
