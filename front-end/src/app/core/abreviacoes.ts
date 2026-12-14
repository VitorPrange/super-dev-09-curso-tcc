import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';

/** Abreviação aprendida com as correções de nome ("WHI" → "WHISKAS"). A regra de aprender fica no back. */
export interface Abreviacao {
  id: number;
  curta: string;
  longa: string;
  vezes: number;
}

export interface NomeExpandido {
  texto: string;
  /** As trocas feitas, para mostrar na tela ("WHI → WHISKAS"). */
  trocas: string[];
}

const PALAVRA = /[\p{L}\p{N}]+/gu;

/** Troca as abreviações conhecidas, só palavra inteira. "AD.CARNE" vira "ADULTO CARNE" (igual ao back). */
export function expandir(texto: string, lista: readonly Abreviacao[]): NomeExpandido {
  const mapa = new Map(lista.map((a) => [a.curta, a.longa]));
  const trocas: string[] = [];
  const trocado = texto.toUpperCase().replace(PALAVRA, (p) => {
    const longa = mapa.get(p);
    if (!longa) return p;
    const t = `${p} → ${longa}`;
    if (!trocas.includes(t)) trocas.push(t);
    return longa;
  });
  return { texto: trocado.replace(/(?<=\p{L})\.(?=\p{L})/gu, ' '), trocas };
}

@Service()
export class AbreviacoesService {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/abreviacoes`;

  listar(): Observable<Abreviacao[]> {
    return this.http.get<Abreviacao[]>(this.url);
  }

  ensinar(curta: string, longa: string): Observable<Abreviacao> {
    return this.http.post<Abreviacao>(this.url, { curta, longa });
  }

  apagar(id: number): Observable<void> {
    return this.http.delete<void>(`${this.url}/${id}`);
  }
}
