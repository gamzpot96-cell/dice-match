"use strict";

for (const button of document.querySelectorAll("[data-mode]")) {
  button.addEventListener("click", () => {
    const selectedMode = button.dataset.mode;
    if (selectedMode === "ai") {
      window.location.href = "ai.html";
      return;
    }
    if (selectedMode === "local") {
      window.location.href = "game.html";
      return;
    }
    if (selectedMode === "online") {
      window.location.href = "online.html";
      return;
    }
  });
}

// 홈 규칙 전문은 접이식 요소가 아닌 별도 모달로 보여줍니다.
const rulesDialog = document.getElementById("rulesDialog");
const openRulesButton = document.getElementById("openRulesButton");
const closeRulesButton = document.getElementById("closeRulesButton");
openRulesButton.addEventListener("click", () => rulesDialog.showModal());
closeRulesButton.addEventListener("click", () => rulesDialog.close());
rulesDialog.addEventListener("click", event => {
  if (event.target === rulesDialog) rulesDialog.close();
});
