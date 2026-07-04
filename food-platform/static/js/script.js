// Mobile navigation toggle
document.addEventListener("DOMContentLoaded", function () {
  const navToggle = document.getElementById("navToggle");
  const siteNav = document.getElementById("siteNav");

  if (navToggle && siteNav) {
    navToggle.addEventListener("click", function () {
      siteNav.classList.toggle("open");
    });
  }

  // Live word count for the gamified review form
  const reviewBody = document.getElementById("reviewBody");
  const wordHint = document.getElementById("wordHint");

  if (reviewBody && wordHint) {
    reviewBody.addEventListener("input", function () {
      const words = reviewBody.value.trim().split(/\s+/).filter(Boolean);
      const count = words.length;
      let tip = "Longer, descriptive reviews earn more points.";
      if (count >= 40) {
        tip = "Nice — you've unlocked the long-form detail bonus.";
      } else if (count >= 15) {
        tip = "Good detail — a few more sentences unlock a bonus at 40 words.";
      }
      wordHint.textContent = count + " words — " + tip;
    });
  }
});
