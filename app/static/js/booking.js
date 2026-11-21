document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("booking-form");
  if (!form) return;
  const panels = [...form.querySelectorAll(".wizard-panel")];
  const indicators = [...document.querySelectorAll(".wizard-step")];
  const next = document.getElementById("wizard-next");
  const back = document.getElementById("wizard-back");
  const submit = document.getElementById("wizard-submit");
  const counter = document.getElementById("step-current");
  const dateInput = document.getElementById("slot-date");
  const slotSelect = document.getElementById("slot-select");
  const slotHelp = document.getElementById("slot-help");
  const priceInputs = [...form.querySelectorAll('input[name="price_item_ids"]')];
  const selectedPriceItems = document.getElementById("selected-price-items");
  const bookingTotal = document.getElementById("booking-total");
  const currencyFormatter = new Intl.NumberFormat(isEnglish ? "en-SA" : "ar-SA", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  const currencyLabel = isEnglish ? "SAR" : "ر.س";
  const isEnglish = document.documentElement.lang === "en";
  let active = 0;
  const digits = isEnglish ? ["1", "2", "3", "4"] : ["١", "٢", "٣", "٤"];
  const labels = isEnglish
    ? {
      name: "Name", phone: "Phone", visit: "Visit type", service: "Service",
      date: "Date", time: "Time", chooseDate: "Choose a date first",
      chooseTime: "Choose an available time", noSlots: "No available times on this date",
      loading: "Loading appointments…", loadError: "Unable to load appointments",
      availableSuffix: " available appointments on the selected date.",
      chooseOtherDate: "Choose another date when the clinic has availability.",
      refresh: "Refresh the page and choose the date again.",
      slotAlert: "Choose an available date and time slot.",
      visitAlert: "Choose a visit type to continue.",
      serviceAlert: "Select at least one priced consultation or service.",
      noItems: "No items selected",
      consentAlert: "Please agree to the use of your information to submit the booking.",
      visitTypes: { "حضورية في العيادة": "In-clinic visit", "استشارة عن بُعد": "Remote consultation" },
    }
    : {
      name: "الاسم", phone: "الهاتف", visit: "نوع الزيارة", service: "الخدمة",
      date: "التاريخ", time: "الفترة", chooseDate: "اختاري اليوم أولاً",
      chooseTime: "اختاري الوقت المناسب", noSlots: "لا توجد أوقات متاحة في هذا اليوم",
      loading: "جارٍ تحميل المواعيد…", loadError: "تعذر تحميل المواعيد",
      availableSuffix: " مواعيد متاحة في اليوم المختار.",
      chooseOtherDate: "اختاري يوماً آخر من الأيام التي فتحتها الطبيبة للحجز.",
      refresh: "حدّثي الصفحة وحاولي اختيار اليوم مرة أخرى.",
      slotAlert: "اختاري يوماً وفترة زمنية ما زالت متاحة.",
      visitAlert: "يرجى اختيار نوع الزيارة للمتابعة.",
      serviceAlert: "اختاري استشارة أو خدمة واحدة على الأقل للمتابعة.",
      noItems: "لم يتم اختيار خدمات",
      consentAlert: "يرجى الموافقة على استخدام البيانات لإرسال طلب الحجز.",
      visitTypes: {},
    };

  function setStep(index, scroll = true) {
    active = index;
    panels.forEach((panel, i) => panel.classList.toggle("active", i === index));
    indicators.forEach((indicator, i) => {
      indicator.classList.toggle("active", i === index);
      indicator.classList.toggle("complete", i < index);
    });
    counter.textContent = digits[index];
    back.hidden = index === 0;
    next.hidden = index === panels.length - 1;
    submit.hidden = index !== panels.length - 1;
    if (index === panels.length - 1) buildReview();
    if (scroll) form.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function getSelectedPriceItems() {
    return priceInputs.filter((input) => input.checked).map((input) => ({
      name: input.dataset.name,
      price: Number(input.dataset.price),
    }));
  }

  function formatPrice(value) {
    return currencyFormatter.format(value);
  }

  function updatePriceSummary() {
    const selectedItems = getSelectedPriceItems();
    priceInputs.forEach((input) => input.closest(".price-option").classList.toggle("is-selected", input.checked));
    selectedPriceItems.textContent = selectedItems.length
      ? selectedItems.map((item) => item.name).join("، ")
      : labels.noItems;
    const total = selectedItems.reduce((sum, item) => sum + item.price, 0);
    bookingTotal.textContent = `${formatPrice(total)} ${currencyLabel}`;
    if (active === panels.length - 1) buildReview();
  }

  function validatePanel() {
    if (active === 1 && !priceInputs.some((input) => input.checked)) {
      alert(labels.serviceAlert);
      priceInputs[0]?.focus();
      return false;
    }
    if (active === 1 && (slotSelect.disabled || !slotSelect.value)) {
      alert(labels.slotAlert);
      dateInput.focus();
      return false;
    }
    const controls = [...panels[active].querySelectorAll("input, select, textarea")];
    for (const control of controls) {
      if (control.type === "file" || control.type === "checkbox") continue;
      if (!control.checkValidity()) {
        control.reportValidity();
        return false;
      }
    }
    const radioNames = [...new Set(controls.filter((field) => field.type === "radio").map((field) => field.name))];
    for (const name of radioNames) {
      if (!panels[active].querySelector(`input[name="${name}"]:checked`)) {
        panels[active].querySelector(`input[name="${name}"]`).focus();
        alert(labels.visitAlert);
        return false;
      }
    }
    return true;
  }

  function buildReview() {
    const selectedSlot = slotSelect.selectedOptions[0];
    const selectedItems = getSelectedPriceItems();
    const itemText = selectedItems.map((item) => `${item.name} (${formatPrice(item.price)})`).join("، ");
    const values = [
      [labels.name, form.elements.patient_name.value],
      [labels.phone, form.elements.phone.value],
      [labels.visit, labels.visitTypes[form.elements.visit_type.value] || form.elements.visit_type.value],
      [labels.service, itemText],
      [isEnglish ? "Total" : "الإجمالي", `${formatPrice(selectedItems.reduce((sum, item) => sum + item.price, 0))} ${currencyLabel}`],
      [labels.date, dateInput.value],
      [labels.time, selectedSlot && selectedSlot.value ? selectedSlot.textContent : ""],
    ];
    const review = document.getElementById("booking-review");
    review.replaceChildren();
    values.forEach(([label, value]) => {
      const row = document.createElement("div");
      const key = document.createElement("small");
      const text = document.createElement("b");
      key.textContent = label;
      text.textContent = value || "—";
      row.append(key, text);
      review.append(row);
    });
  }

  async function loadAvailableSlots() {
    slotSelect.replaceChildren(new Option(labels.loading, ""));
    slotSelect.disabled = true;
    if (!dateInput.value) {
      slotSelect.replaceChildren(new Option(labels.chooseDate, ""));
      slotHelp.textContent = isEnglish ? "Available times are set by the clinic team." : "المواعيد المعروضة يحددها فريق العيادة فقط.";
      return;
    }
    try {
      const response = await fetch(`/api/availability?date=${encodeURIComponent(dateInput.value)}`);
      if (!response.ok) throw new Error("تعذر تحميل الجدول");
      const data = await response.json();
      slotSelect.replaceChildren(new Option(
        data.slots.length ? labels.chooseTime : labels.noSlots,
        "",
      ));
      data.slots.forEach((slot) => slotSelect.add(new Option(slot.label, slot.id)));
      slotSelect.disabled = data.slots.length === 0;
      slotHelp.textContent = data.slots.length
        ? `${data.slots.length}${labels.availableSuffix}`
        : labels.chooseOtherDate;
    } catch (_error) {
      slotSelect.replaceChildren(new Option(labels.loadError, ""));
      slotHelp.textContent = labels.refresh;
    }
  }

  dateInput.addEventListener("change", loadAvailableSlots);
  slotSelect.addEventListener("change", () => {
    if (active === panels.length - 1) buildReview();
  });
  priceInputs.forEach((input) => input.addEventListener("change", updatePriceSummary));

  next.addEventListener("click", () => {
    if (validatePanel()) setStep(Math.min(active + 1, panels.length - 1));
  });
  back.addEventListener("click", () => setStep(Math.max(active - 1, 0)));
  form.addEventListener("submit", (event) => {
    if (!validatePanel() || !form.elements.consent.checked) {
      event.preventDefault();
      if (!form.elements.consent.checked) {
        alert(labels.consentAlert);
        form.elements.consent.focus();
      }
    }
  });
  setStep(0, false);
  updatePriceSummary();
  if (dateInput.value) loadAvailableSlots();
});
