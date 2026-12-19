(() => {
  const toc = document.querySelector("#posts.toc-scroll");
  if (!toc) return;

  const positionAtOldestChapter = () => {
    toc.scrollLeft = Math.max(0, toc.scrollWidth - toc.clientWidth);
  };

  // The source order is newest-to-oldest; the right edge therefore shows Chapter 1.
  positionAtOldestChapter();
  window.requestAnimationFrame(positionAtOldestChapter);
})();
