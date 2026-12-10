import "./style.css";
import { mountBrief } from "./brief";
import { loadDataset } from "./data";

async function boot(): Promise<void> {
  const app = document.getElementById("app")!;
  app.innerHTML = `
    <header>
      <h1>Scout Brief</h1>
      <p class="sub">A one-page pre-match brief for VALORANT coaches: what the next opponent does more often than the league, and how readable our own habits are, with the rounds behind every number.</p>
      <div id="banner"></div>
      <details class="howto">
        <summary>How to read this</summary>
        <ul>
          <li><b>Cards</b> are sentences built from the data. Each says how often a team uses a spot, compared with the league on the same map and side, and how many rounds that is based on. They are ranked by how far above the league the team is.</li>
          <li><b>Evidence</b> under a card lists the rounds behind it (series, round number), so you can check it in the VOD.</li>
          <li><b>The map</b> shows where utility was thrown <i>from</i>, not where it landed. Red means more than the league, blue less. ATK and DEF mark where each side's players stand at the end of freeze time.</li>
          <li><b>Self-scouting</b> runs the same view on our own team and adds a readability score, 0 to 100. It describes repetition in this sample and does not predict results.</li>
        </ul>
      </details>
      <nav aria-label="Brief views">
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
      : `Real match data · ${ds.index.source_note.replace(/ Match data provided by GRID; VALORANT is a trademark of Riot Games\./, "")}`;
    document.getElementById("foot")!.textContent = ds.index.source_note;
    const open = (tab: string) => {
      document.querySelectorAll("nav button").forEach((b) => {
        const selected = (b as HTMLElement).dataset.tab === tab;
        b.classList.toggle("on", selected);
        b.setAttribute("aria-pressed", String(selected));
      });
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
