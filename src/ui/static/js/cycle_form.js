document.addEventListener("DOMContentLoaded", () => {
  const yearInput = document.getElementById("year");
  const startInput = document.getElementById("start_day");
  const endInput = document.getElementById("end_day");

  if (!yearInput || !startInput || !endInput) {
    return;
  }

  const earliestStartDate = startInput.min;

  const syncEndDate = () => {
    const startValue = startInput.value;

    if (!startValue || !startInput.validity.valid) {
      endInput.min = startInput.min;
      return;
    }

    endInput.min = startValue;

    if (!endInput.value || endInput.value < startValue) {
      endInput.value = startValue;
    }
  };

  const syncYear = () => {
    if (!yearInput.value || !yearInput.validity.valid) {
      startInput.min = earliestStartDate;
      startInput.removeAttribute("max");
      syncEndDate();
      return;
    }

    const year = String(Number(yearInput.value));
    const firstDay = `${year}-01-01`;
    const lastDay = `${year}-12-31`;

    startInput.min =
      firstDay > earliestStartDate
        ? firstDay
        : earliestStartDate;

    startInput.max = lastDay;

    syncEndDate();
  };

  yearInput.addEventListener("change", syncYear);
  startInput.addEventListener("change", syncEndDate);

  syncYear();
});
