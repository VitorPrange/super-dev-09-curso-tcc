import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { HistoricoService, Registro, TIPOS_HISTORICO } from '../../core/acompanhamento';
import { reais } from '../../core/api';
import { textoDecimal } from '../../core/mascaras';
import { NOME_DOCUMENTO, NOME_FORMA, VendasService } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { Escolha, Opcao } from '../../shared/escolha';
import { Data } from '../../shared/data';

const ICONE: Record<string, [string, string]> = {
  NOTA_IMPORTADA: ['file', ''],
  NOTA_APLICADA: ['check', ''],
  NOTA_CONCLUIDA: ['check-circle', ''],
  NOTA_REJEITADA: ['ban', 'neu'],
  CADASTRO_PRODUTO: ['plus', ''],
  ALTERACAO_PRODUTO: ['edit', 'blu'],
  ALTERACAO_PRECO: ['tag', 'amb'],
  MARGEM_INDIVIDUAL: ['percent', 'blu'],
  PRECO_TRAVADO: ['lock', 'neu'],
  ESTOQUE: ['box', ''],
  VENDA: ['scan', ''],
  AJUSTE: ['refresh', 'amb'],
  PAGAMENTO: ['cash', 'amb'],
  LANCAMENTO: ['cash', 'blu'],
  MANIFESTACAO: ['shield', 'blu'],
  CONFIGURACAO: ['settings', 'amb'],
};

/** H1 — Histórico (imutável): filtros, agrupado por dia, mini painel com antes e depois. */
@Component({
  selector: 'app-historico',
  imports: [RouterLink, Icon, DatePipe, Escolha, Opcao, Data],
  templateUrl: './historico.html',
  styles: `.ev { display: flex; gap: 14px; align-items: center; padding: 12px 0; border-top: 1px solid var(--line); } .ev .ic { width: 36px; height: 36px; border-radius: var(--r); background: var(--accent-soft); color: var(--accent); display: inline-flex; align-items: center; justify-content: center; flex: none; } .ev .ic.amb { background: var(--warn-soft); color: var(--warn); } .ev .ic.blu { background: var(--info-soft); color: var(--info); } .ev .ic.neu { background: var(--neutral-soft); color: var(--muted); } .link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }`,
})
export class Historico {
  private readonly api = inject(HistoricoService);
  private readonly vendas = inject(VendasService);
  protected readonly reais = reais;
  protected readonly textoDecimal = textoDecimal;
  protected readonly nomeForma = NOME_FORMA;
  protected readonly nomeDocumento = NOME_DOCUMENTO;
  protected readonly tipos = TIPOS_HISTORICO;
  protected readonly porPagina = 30;

  readonly tipo = signal('');
  readonly de = signal('');
  readonly ate = signal('');
  readonly busca = signal('');
  readonly pagina = signal(1);
  readonly aberto = signal<Registro | null>(null);
  /** Registro de venda: o painel mostra a venda inteira (cliente, produtos, pagamento). */
  readonly venda = rxResource({
    params: () => {
      const r = this.aberto();
      return r?.entidade === 'venda' && r.entidade_id ? r.entidade_id : undefined;
    },
    stream: ({ params }) => this.vendas.detalhe(params),
  });

  readonly registros = rxResource({
    params: () => ({ tipo: this.tipo(), de: this.de(), ate: this.ate(), q: this.busca().trim(), pagina: this.pagina(), por_pagina: this.porPagina }),
    stream: ({ params }) => this.api.listar(params),
  });

  readonly totalPaginas = computed(() => Math.max(1, Math.ceil((this.registros.value()?.total ?? 0) / this.porPagina)));

  /** Agrupa por dia, mantendo a ordem (mais recente primeiro). */
  readonly dias = computed(() => {
    const grupos: { dia: string; itens: Registro[] }[] = [];
    for (const r of this.registros.value()?.itens ?? []) {
      const ultimo = grupos.at(-1);
      if (ultimo?.dia === r.dia) ultimo.itens.push(r);
      else grupos.push({ dia: r.dia, itens: [r] });
    }
    return grupos;
  });

  filtrar(campo: 'tipo' | 'de' | 'ate' | 'busca', valor: string): void {
    this[campo].set(valor);
    this.pagina.set(1);
  }

  irPara(p: number): void {
    this.pagina.set(Math.min(Math.max(1, p), this.totalPaginas()));
  }

  icone(r: Registro): [string, string] {
    return ICONE[r.tipo] ?? ['info', 'neu'];
  }

  nomeTipo(tipo: string): string {
    return this.tipos.find((t) => t.valor === tipo)?.nome ?? (tipo === 'NOTA_APLICADA' ? 'Nota aplicada' : tipo === 'NOTA_IMPORTADA' ? 'Nota importada' : tipo);
  }

  linkNota(r: Registro): (string | number)[] | null {
    if (r.entidade === 'nota' && r.entidade_id) return ['/notas', r.entidade_id];
    if (r.entidade === 'produto' && r.entidade_id) return ['/produtos', r.entidade_id];
    return null;
  }

  /** Lista "campo: antes → depois" para o mini painel. */
  mudancas(r: Registro): { campo: string; antes: string; depois: string }[] {
    const chaves = new Set([...Object.keys(r.antes ?? {}), ...Object.keys(r.depois ?? {})]);
    const dinheiro = r.tipo === 'ALTERACAO_PRECO';  // "Desfazer preços": as chaves são nomes de produto
    return [...chaves].map((c) => ({
      campo: c.replaceAll('_', ' '), antes: this.valor(c, r.antes?.[c], dinheiro), depois: this.valor(c, r.depois?.[c], dinheiro),
    }));
  }

  private valor(campo: string, v: unknown, dinheiro = false): string {
    if (v === undefined || v === null || v === '') return '—';
    if (typeof v === 'number' && (dinheiro || campo.startsWith('preco') || campo.startsWith('valor') || campo === 'total')) return reais(v);
    if (typeof v === 'number') return textoDecimal(v);
    if (typeof v === 'boolean') return v ? 'sim' : 'não';
    if (typeof v === 'object') return JSON.stringify(v);
    return String(v);
  }
}
