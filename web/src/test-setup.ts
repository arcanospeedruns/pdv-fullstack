import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// O jsdom ainda não tem showModal. Este imita o que importa aqui: abre e foca o primeiro botão.
HTMLDialogElement.prototype.showModal = function () {
  this.open = true;
  this.querySelector<HTMLElement>("button, input")?.focus();
};
HTMLDialogElement.prototype.close = function () {
  this.open = false;
};

afterEach(() => {
  cleanup();
  localStorage.clear();
  sessionStorage.clear();
});
