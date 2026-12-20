(() => {
  // Follow.it form action. Keep the endpoint centralized here.
  const BLOG_SUBSCRIPTION_ACTION_URL = "https://api.follow.it/subscription-form/VGR6bUFLMGVCQVgxTElIREpoWGJRcFBLQ1I2dlErL3ZHTVMvN1Zyb2dmaE5DbitCT3pxZEtIbjB0NVBQYzFVN2ZQWFBrN0NQTlZjdzhYc1N3d1lnR21yTWN6SHVpaXp0TUNSSGFQS3IxS055a2ZQelg2MjNiczYySEZrbFZjM1h8Ny9KTHprUFlnTGhuSkRLZjloSTRlRzBEMTNFc2lYY21xUlpYZ1NzdVFXND0=/8";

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
      form.method = "post";
      form.target = "_blank"; // open a pop-up for sub redirction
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
