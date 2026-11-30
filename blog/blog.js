(() => {
  const postsEl = document.querySelector("#posts");
  const tagsEl = document.querySelector("#tags");
  const searchEl = document.querySelector("#search");
  const emptyEl = document.querySelector("#empty");

  if (!postsEl || !tagsEl || !searchEl || !emptyEl) return;

  // The post cards are pre-rendered in blog/index.html. This script only
  // adds interactive filters; crawlers and no-JavaScript readers can see
  // every article link directly in the delivered HTML.
  const cards = [...postsEl.querySelectorAll(".post-card")];
  const state = { query: "", tag: "All" };

  const escapeHtml = value =>
    String(value).replace(/[&<>"']/g, char => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#039;"
    }[char]));

  const cardTags = card => {
    try {
      const tags = JSON.parse(card.dataset.tags || "[]");
      return Array.isArray(tags) ? tags.filter(Boolean) : [];
    } catch {
      return [];
    }
  };

  const allTags = [...new Set(cards.flatMap(cardTags))]
    .sort((a, b) => a.localeCompare(b));

  tagsEl.innerHTML = ["All", ...allTags].map(tag =>
    '<button class="tag' + (tag === "All" ? " active" : "") +
    '" type="button" data-tag="' + escapeHtml(tag) + '">' +
    escapeHtml(tag) + "</button>"
  ).join("");

  function render() {
    const query = state.query.trim().toLocaleLowerCase();
    let visibleCount = 0;

    for (const card of cards) {
      const matchesQuery = !query ||
        card.textContent.toLocaleLowerCase().includes(query);
      const matchesTag = state.tag === "All" ||
        cardTags(card).includes(state.tag);
      const visible = matchesQuery && matchesTag;

      card.hidden = !visible;
      if (visible) visibleCount += 1;
    }

    emptyEl.hidden = visibleCount !== 0;
  }

  tagsEl.addEventListener("click", event => {
    const button = event.target.closest("[data-tag]");
    if (!button || !tagsEl.contains(button)) return;

    state.tag = button.dataset.tag;
    tagsEl.querySelectorAll(".tag").forEach(el => {
      el.classList.toggle("active", el === button);
    });
    render();
  });

  searchEl.addEventListener("input", event => {
    state.query = event.target.value;
    render();
  });

  render();
})();
