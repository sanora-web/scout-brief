import "./style.css";
import { mountBrief } from "./brief";
import { loadDataset } from "./data";

async function boot(): Promise<void> {
  const app = document.getElementById("app")!;
  app.innerHTML = `
    <header>
      <h1>Scout Brief</h1>
      <p class="sub">Pre-match VALORANT scouting: opponent habits and our own, with the evidence next to every number.</p>
      <div id="banner"></div>
      <nav>
        <button data-tab="opponent" class="on">Opponent brief</button>
        <button data-tab="self">Self-scouting</button>
      </nav>
    </header>
    <main id="view"></main>
    <footer id="foot"></footer>`;
  const view = document.getElementById("view")!;
  try {
    const ds = await loadDataset();
    const banner = document.getElementById("banner")!;
    banner.className = ds.index.synthetic ? "banner synthetic" : "banner";
    banner.textContent = ds.index.synthetic
      ? "SYNTHETIC SAMPLE DATA: invented teams, maps and numbers, only here so the interface can be built and tested."
      : `Data generated ${ds.index.generated_at}`;
    document.getElementById("foot")!.textContent = ds.index.source_note;
    const open = (tab: string) => {
      document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", (b as HTMLElement).dataset.tab === tab));
      void mountBrief(view, ds, tab === "self" ? "self" : "opponent");
    };
    document.querySelectorAll("nav button").forEach((b) =>
      b.addEventListener("click", () => open((b as HTMLElement).dataset.tab!)));
    open("opponent");
  } catch (err) {
    view.textContent = `Could not load data: ${(err as Error).message}`;
  }
}
void boot();
