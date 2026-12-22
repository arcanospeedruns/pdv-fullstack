import { type ReactNode, useEffect, useId, useRef } from "react";

/** O <dialog> do navegador já prende o foco, fecha com Esc e devolve o foco ao sair. */
export function Dialog(props: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (dialog === null) return;
    dialog.showModal();
    // O showModal põe o foco no primeiro botão, o "Voltar", e um Enter fecharia a janela.
    // O autoFocus do React não serve: ele roda antes, com o <dialog> ainda escondido.
    const target =
      dialog.querySelector<HTMLElement>("[data-autofocus]") ??
      dialog.querySelector<HTMLElement>("form input");
    target?.focus();
    return () => dialog.close();
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        // Quem fecha é o React, tirando o componente da tela.
        event.preventDefault();
        props.onClose();
      }}
    >
      <header>
        <h2 id={titleId}>{props.title}</h2>
        <button type="button" className="quiet" onClick={props.onClose}>
          Voltar
        </button>
      </header>
      {props.children}
    </dialog>
  );
}
