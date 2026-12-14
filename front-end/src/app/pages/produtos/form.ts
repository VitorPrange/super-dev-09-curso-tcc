import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { mensagemDeErro } from '../../core/api';
import { campoReais, mascarar, textoDecimal } from '../../core/mascaras';
import { paraCentavos } from '../../core/notas';
import { MarcaRestrita, ProdutoGravar, ProdutosService } from '../../core/produtos';
import { EstoqueService } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { Escolha, Opcao } from '../../shared/escolha';

export const UNIDADES = ['UN', 'SC', 'KG', 'L', 'CX', 'PC', 'FD', 'M'];

/**
 * P3 — Novo produto / Editar produto. `estado`: undefined (novo) | 'editar' (com `id`).
 * `?codigo=` vem da venda rápida ("Cadastrar produto com este código") e preenche o código de barras.
 */
@Component({
  selector: 'app-produto-form',
  imports: [RouterLink, Icon, Escolha, Opcao, CampoMascara, NgTemplateOutlet],
  templateUrl: './form.html',
  styles: `.link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }`,
})
export class ProdutoForm {
  private readonly api = inject(ProdutosService);
  private readonly estoque = inject(EstoqueService);
  private readonly router = inject(Router);
  protected readonly unidades = UNIDADES;
  protected readonly textoDecimal = textoDecimal;

  readonly estado = input<string>();
  readonly id = input<string>();
  readonly codigo = input<string>();
  readonly editando = computed(() => this.estado() === 'editar' && !!Number(this.id()));

  readonly categorias = rxResource({ stream: () => this.api.categorias() });
  readonly precos = rxResource({ stream: () => this.api.margemGlobal() });
  readonly config = rxResource({ stream: () => this.estoque.config() });
  readonly produto = rxResource({
    params: () => (this.editando() ? Number(this.id()) : undefined),
    stream: ({ params }) => this.api.detalhe(params),
  });

  readonly nome = signal('');
  readonly categoria = signal<number | null>(null);
  readonly unidade = signal('UN');
  readonly codigoBarras = signal('');
  readonly codigoBalanca = signal('');
  readonly ncm = signal('');
  readonly observacoes = signal('');
  readonly preco = signal('');
  readonly estoqueInicial = signal('0');
  readonly minimo = signal('');
  readonly margem = signal('');
  readonly travado = signal(false);
  readonly marca = signal<MarcaRestrita>('AUTO');

  readonly erro = signal<string | null>(null);
  readonly erroCodigo = signal<{ texto: string; produtoId: number | null; balanca: boolean } | null>(null);
  readonly salvando = signal(false);

  constructor() {
    // Preenche o formulário quando o produto (edição) ou o ?codigo= (novo) chegam.
    effect(() => {
      const p = this.produto.value();
      if (!p) return;
      untracked(() => {
        this.nome.set(p.nome);
        this.categoria.set(p.categoria.id);
        this.unidade.set(p.unidade_venda);
        this.codigoBarras.set(p.codigo_barras ?? '');
        this.codigoBalanca.set(p.codigo_balanca != null ? String(p.codigo_balanca) : '');
        this.ncm.set(mascarar('ncm', p.ncm ?? ''));
        this.observacoes.set(p.observacoes ?? '');
        this.preco.set(campoReais(p.preco_venda));
        this.minimo.set(textoDecimal(p.estoque_minimo));
        this.margem.set(textoDecimal(p.margem_individual));
        this.travado.set(p.preco_travado);
        this.marca.set(p.restrita_marca);
      });
    });
    effect(() => {
      const c = this.codigo();
      if (c && !this.editando()) untracked(() => this.codigoBarras.set(c.replace(/\D/g, '')));
    });
    effect(() => {
      const cfg = this.config.value();
      if (cfg && !this.editando()) untracked(() => this.minimo() === '' && this.minimo.set(textoDecimal(cfg.estoque_minimo_padrao)));
    });
  }

  salvar(): void {
    const preco = paraCentavos(this.preco());
    const ncm = this.ncm().replace(/\D/g, '');
    const codigo = this.codigoBarras().replace(/\D/g, '');
    const balanca = this.codigoBalanca().trim() ? Number(this.codigoBalanca()) : null;
    const margem = this.margem().trim() ? Number(this.margem().replace(',', '.')) : null;
    const minimo = Number(this.minimo().replace(',', '.') || 0);
    const inicial = Number(this.estoqueInicial().replace(',', '.') || 0);
    const faltando = [
      !this.nome().trim() && 'nome',
      !this.categoria() && 'categoria',
      (preco == null || preco < 0) && 'preço de venda',
    ].filter(Boolean);
    if (faltando.length) return this.erro.set(`Preencha: ${faltando.join(', ')}.`);
    if (codigo && (codigo.length < 8 || codigo.length > 14)) return this.erro.set('O código de barras tem de 8 a 14 dígitos.');
    if (balanca != null && (!Number.isInteger(balanca) || balanca < 1 || balanca > 9999)) return this.erro.set('O código na balança é um número de 1 a 9999.');
    if (ncm && ncm.length !== 8) return this.erro.set('O NCM tem 8 dígitos.');
    if (margem != null && (isNaN(margem) || margem < 0 || margem > 999)) return this.erro.set('Margem individual inválida.');
    if (isNaN(minimo) || minimo < 0 || isNaN(inicial) || inicial < 0) return this.erro.set('Quantidades não podem ser negativas.');

    const corpo: ProdutoGravar = {
      nome: this.nome().trim().toUpperCase(), categoria_id: this.categoria()!, unidade_venda: this.unidade(), preco_venda: preco!,
      estoque_minimo: minimo, codigo_barras: codigo || null, codigo_balanca: balanca, ncm: ncm || null, restrita_marca: this.marca(),
      preco_travado: this.travado(), margem_individual: margem, observacoes: this.observacoes().trim() || null,
    };
    this.salvando.set(true);
    this.erro.set(null);
    this.erroCodigo.set(null);
    const pedido = this.editando()
      ? this.api.alterar(Number(this.id()), corpo)
      : this.api.criar({ ...corpo, estoque_inicial: inicial });
    pedido.subscribe({
      next: (p) => {
        this.salvando.set(false);
        this.router.navigate(['/produtos', p.id]);
      },
      error: (e) => {
        this.salvando.set(false);
        const detalhe = (e as { error?: { detail?: { mensagem?: string; produto_id?: number; campo?: string } } })?.error?.detail;
        if (detalhe && typeof detalhe === 'object' && detalhe.mensagem) {
          this.erroCodigo.set({ texto: detalhe.mensagem, produtoId: detalhe.produto_id ?? null, balanca: detalhe.campo === 'codigo_balanca' });
        } else {
          this.erro.set(mensagemDeErro(e));
        }
      },
    });
  }
}
