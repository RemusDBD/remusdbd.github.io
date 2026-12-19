(() => {
  // Phase 2: paste the RSS-to-email provider's form action URL here.
  // This is the only subscription endpoint setting used by the site.
  const BLOG_SUBSCRIPTION_ACTION_URL = "";

  const toc = document.querySelector("#posts.toc-scroll");
  if (toc) {
    const positionAtOldestChapter = () => {
      toc.scrollLeft = Math.max(0, toc.scrollWidth - toc.clientWidth);
    };

    // The source order is newest-to-oldest; the right edge therefore shows Chapter 1.
    positionAtOldestChapter();
    window.requestAnimationFrame(positionAtOldestChapter);
  }

  document.querySelectorAll("[data-subscription-form]").forEach((form) => {
    const input = form.querySelector('input[name="email"]');
    const submitButton = form.querySelector('button[type="submit"]');
    const status = form.querySelector("[data-subscription-status]");
    const endpoint = BLOG_SUBSCRIPTION_ACTION_URL.trim();
    const validEndpoint = /^https:\/\//i.test(endpoint);

    if (validEndpoint) {
      form.action = endpoint;
      form.method = "get";
      if (input) input.disabled = false;
      if (submitButton) submitButton.disabled = false;
      if (status) status.textContent = "";
    } else {
      if (input) input.disabled = true;
      if (submitButton) submitButton.disabled = true;
      if (status) {
        status.textContent = endpoint
          ? "訂閱設定無效。可先使用 RSS 閱讀新章。"
          : "電子郵件訂閱尚未啟用。可先使用 RSS 閱讀新章。";
      }
    }

    form.addEventListener("submit", (event) => {
      if (!validEndpoint) {
        event.preventDefault();
        if (status) {
          status.textContent = endpoint
            ? "訂閱設定無效。可先使用 RSS 閱讀新章。"
            : "電子郵件訂閱尚未啟用。可先使用 RSS 閱讀新章。";
        }
      }
    });
  });
})();
