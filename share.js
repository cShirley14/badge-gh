const draft = document.getElementById("share-draft");
const copyButton = document.getElementById("copy-draft");
const copyStatus = document.getElementById("copy-status");

if (draft && copyButton && copyStatus) {
  copyButton.addEventListener("click", async () => {
    try {
      if (!navigator.clipboard) throw new Error("Clipboard unavailable");
      await navigator.clipboard.writeText(draft.value);
      copyStatus.textContent = "Copied! Paste it into your LinkedIn post.";
    } catch (error) {
      draft.focus();
      draft.select();
      copyStatus.textContent = "Select and copy the draft, then paste it into LinkedIn.";
    }
  });
}
