import { DatePipe } from '@angular/common';
import { Component, computed, inject, input } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { reais } from '../../core/api';
import { numeroNota } from '../../core/notas';
import { ProdutosService } from '../../core/produtos';
import { NOME_MOVIMENTO, TipoMovimento } from '../../core/vendas';
import { Icon } from '../../shared/icon';

const NOME_MARGEM: Record<string, string> = { INDIVIDUAL: 'Individual', NOTA: 'Da nota', GLOBAL: 'Global' };
const NOME_ORIGEM_PRECO: Record<string, string> = { CADASTRO: 'Cadastro', MANUAL: 'Manual', NOTA: 'Nota' };

/** P2 — Detalhe do produto. `estado` = aba aberta: undefined (Geral) | 'estoque' | 'precos' | 'fornecedores'. */
@Component({
  selector: 'app-produto-detalhe',
  imports: [RouterLink, Icon, DatePipe],
  templateUrl: './detalhe.html',
})
export class ProdutoDetalhe {
  private readonly api = inject(ProdutosService);
  protected readonly reais = reais;
  protected readonly numeroNota = numeroNota;
  protected readonly nomeMargem = NOME_MARGEM;
  protected readonly nomeOrigem = NOME_ORIGEM_PRECO;

  readonly estado = input<string>();
  readonly id = input<string>();

  readonly produto = rxResource({
    params: () => Number(this.id()) || undefined,
    stream: ({ params }) => this.api.detalhe(params),
  });
  readonly precos = rxResource({ stream: () => this.api.margemGlobal() });

  /** Saídas (vendas, perdas, saídas manuais) entre as últimas movimentações carregadas. */
  readonly saidas = computed(() =>
    (this.produto.value()?.movimentos ?? []).filter((m) => m.quantidade < 0 && m.tipo !== 'AJUSTE').reduce((s, m) => s - m.quantidade, 0),
  );

  nomeMovimento(tipo: string): string {
    return NOME_MOVIMENTO[tipo as TipoMovimento] ?? tipo;
  }

  custo(valor: number | null): string {
    return valor == null ? '—' : reais(Math.round(valor * 100));
  }
}
