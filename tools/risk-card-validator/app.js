'use strict';

const form = document.querySelector('#risk-form');
const basis = document.querySelector('#basis');
const error = document.querySelector('#basis-error');
const result = document.querySelector('#result');
const risk = document.querySelector('#risk');
const consequence = document.querySelector('#consequence');
const nextStep = document.querySelector('#next-step');
const initialValues = { risk: risk.value, basis: basis.value, consequence: consequence.value, nextStep: nextStep.value };
let checked = false;

function showResult(state, title, detail = '') {
  const heading = document.createElement('strong');
  heading.textContent = title;
  result.replaceChildren(heading);
  if (detail) result.append(document.createTextNode(detail));
  result.dataset.state = state;
  result.hidden = false;
}

function resetValidation() {
  checked = false;
  basis.removeAttribute('aria-invalid');
  error.hidden = true;
  result.hidden = true;
  result.replaceChildren();
}

form.addEventListener('submit', event => {
  event.preventDefault();
  const filled = basis.value.replace(/[\s\u200b-\u200d\u2060\ufeff]/gu, '').length > 0;
  checked = true;
  basis.setAttribute('aria-invalid', String(!filled));
  error.hidden = filled;
  if (filled) {
    showResult('success', 'Проверка формы пройдена', 'Поле «Основание» заполнено. Теперь сверьте утверждение карточки с исходной заметкой.');
  } else {
    showResult('error', 'Поле «Основание» пустое', 'Добавьте подтверждающий фрагмент и укажите источник.');
    basis.focus();
  }
});

form.addEventListener('input', () => {
  if (!checked) return;
  resetValidation();
  showResult('changed', 'Карточка изменена', 'Проверьте форму снова.');
});

function loadExample(filled) {
  resetValidation();
  risk.value = initialValues.risk;
  basis.value = filled ? initialValues.basis : '';
  consequence.value = initialValues.consequence;
  nextStep.value = initialValues.nextStep;
  basis.focus();
}

document.querySelector('#example-filled').addEventListener('click', () => loadExample(true));
document.querySelector('#example-empty').addEventListener('click', () => loadExample(false));
document.querySelector('#clear').addEventListener('click', () => {
  form.reset();
  for (const field of form.querySelectorAll('textarea')) field.value = '';
  resetValidation();
  risk.focus();
});

const version = document.querySelector('#version');
if (/^[a-f0-9]{40}$/.test(version.textContent)) {
  const sha = version.textContent;
  version.textContent = sha.slice(0, 7);
  version.href = `https://github.com/densmirnov/acme-labs/commit/${sha}`;
} else {
  version.textContent = 'локальная';
  version.href = 'https://github.com/densmirnov/acme-labs/tree/main/tools/risk-card-validator';
}
