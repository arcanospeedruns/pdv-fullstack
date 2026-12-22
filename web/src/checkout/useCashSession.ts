import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { openCashSessionsQuery } from "../api/queries";
import { readStored } from "../lib/storage";

const KEY = "pdv.register";
const isRegister = (value: unknown): value is number => Number.isInteger(value);

/** Este navegador guarda só o número do caixa. Se ele está aberto, quem diz é a API. */
export function useCashSession() {
  const [register, setRegister] = useState(() => readStored(localStorage, KEY, isRegister));
  const query = useQuery(openCashSessionsQuery);
  const openSessions = query.data?.items ?? [];

  return {
    query,
    openSessions,
    current: openSessions.find((session) => session.register_number === register) ?? null,
    chooseRegister: (number: number) => {
      localStorage.setItem(KEY, JSON.stringify(number));
      setRegister(number);
    },
  };
}
