const labels = {
  design: "Design",
  verification: "Verification",
  materialPanel: "Material & files",
  tolerance: "Width study",
  nonlinear: "Tensile test",
  measurements: "Measurements",
  pareto: "Pareto",
  audit: "ML check",
  compare: "Compare",
  library: "History",
};
const nav = document.getElementById("sections");
const entries = Object.entries(labels).map(([id, title]) => {
  const section = document.getElementById(id);
  const button = document.createElement("button");
  button.textContent = title;
  button.setAttribute("aria-controls", id);
  button.onclick = () =>
    section.scrollIntoView({
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  nav.append(button);
  return { button, section };
});
function sync() {
  let active = entries[0];
  for (const item of entries) {
    item.button.hidden = item.section.hidden;
    if (
      !item.section.hidden &&
      item.section.getBoundingClientRect().top <= nav.offsetHeight + 50
    )
      active = item;
  }
  if (
    window.innerHeight + window.scrollY >=
    document.documentElement.scrollHeight - 2
  )
    active = entries.filter((e) => !e.section.hidden).at(-1);
  for (const item of entries)
    item.button.setAttribute(
      "aria-current",
      item === active ? "location" : "false",
    );
}
const observer = new MutationObserver(sync);
for (const { section } of entries)
  observer.observe(section, { attributes: true, attributeFilter: ["hidden"] });
window.addEventListener("scroll", sync, { passive: true });
sync();
