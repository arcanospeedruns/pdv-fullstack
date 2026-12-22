import type { ComponentProps } from "react";

const MAX_DIGITS = 9;
const format = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2 });

type Props = Omit<ComponentProps<"input">, "value" | "onChange" | "type"> & {
  cents: number | null;
  onCents: (cents: number | null) => void;
};

/**
 * Os dígitos entram pela direita, como em maquininha: 1250 vira 12,50.
 * O valor já nasce em centavos, sem passar por número quebrado nem por dúvida entre ponto e vírgula.
 */
export function MoneyInput({ cents, onCents, ...rest }: Props) {
  return (
    <span className="money-input">
      <input
        {...rest}
        inputMode="numeric"
        autoComplete="off"
        placeholder="0,00"
        value={cents === null ? "" : format.format(cents / 100)}
        onFocus={(event) => event.target.select()}
        onChange={(event) => {
          const digits = event.target.value.replace(/\D/g, "").slice(0, MAX_DIGITS);
          onCents(digits === "" ? null : Number(digits));
        }}
      />
    </span>
  );
}
