import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { catchError, of } from 'rxjs';
import { mensagemDeErro, reais } from '../../core/api';
import { textoDecimal } from '../../core/mascaras';
import { FiltroProdutos, ProdutosService, SituacaoEstoque, hojeArquivo, salvarArquivo } from '../../core/produtos';
import { Icon } from '../../shared/icon';
import { Escolha, Opcao } from '../../shared/escolha';
import { AbasEstoque } from '../estoque/abas';

type Chip = 'todos' | 'baixo' | 'sem' | 'restrita' | 'travado' | 'margem';

/** P1 — Lista de produtos (dados da API). `estado` = 'baixo-estoque' abre com o filtro aplicado. */
@Component({
  selector: 'app-produtos',
  imports: [RouterLink, Icon, DatePipe, AbasEstoque, Escolha, Opcao],
  templateUrl: './lista.html',
})
export class Produtos {
  private readonly api = inject(ProdutosService);
  protected readonly reais = reais;
  protected readonly textoDecimal = textoDecimal;

  readonly estado = input<string>();

  readonly busca = signal('');
  readonly chipEscolhido = signal<Chip | null>(null);
  readonly chip = computed<Chip>(() => this.chipEscolhido() ?? (this.estado() === 'baixo-estoque' ? 'baixo' : 'todos'));
  readonly categoriaId = signal<number | null>(null);
  readonly ordenar = signal('nome');
  readonly incluirInativos = signal(false);
  readonly pagina = signal(1);
  readonly porPagina = 25;

  readonly categorias = toSignal(this.api.categorias().pipe(catchError(() => of([]))), { initialValue: [] });

  private readonly filtro = computed<FiltroProdutos>(() => {
    const c = this.chip();
    const estoque: Record<string, SituacaoEstoque> = { baixo: 'BAIXO', sem: 'SEM' };
    return {
      q: this.busca().trim(),
      categoria_id: this.categoriaId() ?? undefined,
      estoque: estoque[c],
      restrita: c === 'restrita' || undefined,
      travado: c === 'travado' || undefined,
      margem_individual: c === 'margem' || undefined,
      incluir_inativos: this.incluirInativos(),
      ordenar: this.ordenar(),
      pagina: this.pagina(),
      por_pagina: this.porPagina,
    };
  });

  readonly exportando = signal(false);
  readonly erroExportar = signal<string | null>(null);

  /** "Exportar lista": o catálogo inteiro com os filtros de agora, numa planilha que abre no Excel. */
  exportar(): void {
    this.exportando.set(true);
    this.erroExportar.set(null);
    this.api.exportar(this.filtro()).subscribe({
      next: (blob) => { salvarArquivo(blob, `produtos-${hojeArquivo()}.csv`); this.exportando.set(false); },
      error: (e) => { this.erroExportar.set(mensagemDeErro(e)); this.exportando.set(false); },
    });
  }

  readonly produtos = rxResource({ params: () => this.filtro(), stream: ({ params }) => this.api.listar(params) });
  readonly erro = computed(() => (this.produtos.error() ? mensagemDeErro(this.produtos.error()) : null));
  readonly totalPaginas = computed(() => Math.max(1, Math.ceil((this.produtos.value()?.total ?? 0) / this.porPagina)));
  readonly faixa = computed(() => {
    const p = this.produtos.value();
    if (!p || !p.total) return '0 produtos';
    const ini = (p.pagina - 1) * p.por_pagina + 1;
    return `${ini}–${ini + p.itens.length - 1} de ${p.total} produtos`;
  });
  readonly semFiltro = computed(() => this.chip() === 'todos' && !this.busca().trim() && this.categoriaId() === null);

  escolherChip(c: Chip): void {
    this.chipEscolhido.set(c);
    this.pagina.set(1);
  }
  buscar(valor: string): void {
    this.busca.set(valor);
    this.pagina.set(1);
  }
  escolherCategoria(valor: string): void {
    this.categoriaId.set(valor ? Number(valor) : null);
    this.pagina.set(1);
  }
  irPara(p: number): void {
    if (p >= 1 && p <= this.totalPaginas()) this.pagina.set(p);
  }
  alternarAtivo(id: number, ativo: boolean): void {
    (ativo ? this.api.desativar(id) : this.api.reativar(id)).subscribe(() => this.produtos.reload());
  }
}
