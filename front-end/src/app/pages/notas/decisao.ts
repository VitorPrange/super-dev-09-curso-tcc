import { DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { Observable } from 'rxjs';
import { mensagemDeErro, reais } from '../../core/api';
import {
  DecisaoNota,
  DecisaoService,
  EscolhaItem,
  ItemDecisao,
  MarcaRestrita,
  RevisaoService,
  itemNovo,
  numeroNota,
  paraCentavos,
} from '../../core/notas';
import { ProdutoLinha, ProdutosService } from '../../core/produtos';
import { Icon } from '../../shared/icon';
import { Steps } from '../../shared/steps';

type Painel = { tipo: 'cadastrar' | 'vincular'; item: ItemDecisao } | null;

interface FormCadastro {
  nome: string;
  categoria_id: string;
  unidade_venda: string;
  fator: string;
  estoque_minimo: string;
  codigo_barras: string;
  restrita_marca: MarcaRestrita;
}

/** Etapa 3 — Você decide o que vai mudar (Dec-1 a Dec-11, N2, N7), ligada à API. */
@Component({
  selector: 'app-nota-decisao',
  imports: [RouterLink, Icon, Steps, DatePipe],
  templateUrl: './decisao.html',
  styles: `
    .dec { border: 1px solid var(--line); border-radius: var(--r-card); padding: 12px 14px; display: flex; flex-wrap: wrap; gap: 10px 14px; align-items: center; }
    .dec > .grow { flex: 1 1 280px; }
    .seg { display: inline-flex; border: 1px solid var(--line); border-radius: var(--r); overflow: hidden; }
    .seg button { padding: 8px 12px; font: inherit; font-size: 13px; border: 0; border-right: 1px solid var(--line); background: var(--surface); color: var(--muted); white-space: nowrap; cursor: pointer; }
    .seg > :last-child { border-right: 0; }
    .seg .on { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
    .price-in { width: 120px; height: 36px; }
    .confirm { background: var(--warn-soft); border: 1px solid var(--warn-line); border-radius: var(--r); padding: 12px 14px; display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
    .option { cursor: pointer; width: 100%; font: inherit; }
    .tabs .link { background: none; border: 0; font: inherit; cursor: pointer; }
    .qtd { width: 120px; height: 36px; }
  `,
})
export class NotaDecisao {
  private readonly api = inject(DecisaoService);
  private readonly revisao = inject(RevisaoService);
  private readonly produtos = inject(ProdutosService);
  private readonly router = inject(Router);
  protected readonly reais = reais;
  protected readonly numeroNota = numeroNota;
  protected readonly itemNovo = itemNovo;

  readonly id = input.required<string>();
  readonly estado = input<string>();
  private readonly notaId = computed(() => Number(this.id()));

  readonly nota = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.revisao.nota(params) });
  readonly dados = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.api.carregar(params) });
  readonly categorias = rxResource({ stream: () => this.produtos.categorias() });

  readonly erro = signal<string | null>(null);
  readonly falhaAplicar = signal<string | null>(null);
  readonly ocupado = signal(false);
  readonly aplicando = signal(false);
  readonly autorizado = signal(false);
  readonly confirmarRejeicao = signal(false);
  readonly editando = signal<number | null>(null);
  readonly painel = signal<Painel>(null);
  readonly margemCampo = signal<string | null>(null);

  readonly itens = computed(() => this.dados.value()?.itens ?? []);
  readonly novos = computed(() => this.itens().filter((i) => itemNovo(i)));
  readonly precos = computed(() =>
    this.itens().filter((i) => !itemNovo(i) && (i.estado === 'AUMENTO' || i.estado === 'REDUCAO')),
  );
  readonly semAlteracao = computed(() =>
    this.itens().filter((i) => !itemNovo(i) && (i.estado === 'SEM_MUDANCA' || i.estado === 'TRAVADO')),
  );
  readonly comEstoque = computed(() => this.itens().filter((i) => i.decisao !== 'NAO_CADASTRAR'));
  readonly totalParcelas = computed(() => (this.dados.value()?.parcelas ?? []).reduce((s, p) => s + p.valor, 0));

  readonly margem = computed(() => {
    const d = this.dados.value();
    return d ? (d.margem_nota ?? d.margem_global) : 0;
  });
  readonly fatorMargem = computed(() => (1 + this.margem() / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2 }));

  // --- N2 ---
  readonly form = signal<FormCadastro>(this.formVazio());
  readonly busca = signal('');
  readonly escolhido = signal<number | null>(null);
  readonly resultados = rxResource({
    params: () => (this.painel()?.tipo === 'vincular' && this.busca().trim().length >= 2 ? this.busca().trim() : undefined),
    stream: ({ params }) => this.produtos.listar({ q: params, por_pagina: 8 }),
  });

  // --- Parcela ---
  readonly novaParcela = signal<{ vencimento: string; valor: string } | null>(null);

  private formVazio(): FormCadastro {
    return { nome: '', categoria_id: '', unidade_venda: '', fator: '1', estoque_minimo: '', codigo_barras: '', restrita_marca: 'AUTO' };
  }

  campo(nome: keyof FormCadastro, valor: string): void {
    this.form.update((f) => ({ ...f, [nome]: valor }));
  }

  private executar(obs: Observable<DecisaoNota>, depois?: () => void): void {
    this.ocupado.set(true);
    this.erro.set(null);
    obs.subscribe({
      next: (d) => {
        this.ocupado.set(false);
        this.dados.set(d);
        depois?.();
      },
      error: (e) => {
        this.ocupado.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  escolher(i: ItemDecisao, corpo: EscolhaItem, depois?: () => void): void {
    this.executar(this.api.escolher(this.notaId(), i.item_id, corpo), depois);
  }

  // --- Margem desta nota (Dec-6) ---
  aplicarMargem(padrao = false): void {
    const texto = this.margemCampo();
    const pct = texto === null || texto.trim() === '' ? null : Number(texto.replace(',', '.'));
    if (pct !== null && (isNaN(pct) || pct < 0)) {
      this.erro.set('Digite uma margem maior ou igual a zero.');
      return;
    }
    this.ocupado.set(true);
    this.revisao.margemNota(this.notaId(), pct, padrao).subscribe({
      next: () => {
        this.margemCampo.set(null);
        this.dados.reload();
        this.ocupado.set(false);
      },
      error: (e) => {
        this.ocupado.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  // --- Preço manual (Dec-7) ---
  precoManual(i: ItemDecisao, texto: string): void {
    const preco = paraCentavos(texto);
    if (preco === null || preco <= 0) {
      this.erro.set('Digite um preço maior que zero.');
      return;
    }
    if (preco === i.preco_proposto) return;
    this.ocupado.set(true);
    this.revisao.preco(this.notaId(), i.item_id, { acao: 'MANUAL', preco }).subscribe({
      next: () => {
        this.editando.set(null);
        // Editar o preço é um pedido para atualizar (Dec-7).
        this.escolher(i, { decisao: 'ATUALIZAR' });
      },
      error: (e) => {
        this.ocupado.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  precoTexto(centavos: number | null): string {
    return centavos === null ? '' : (centavos / 100).toFixed(2).replace('.', ',');
  }

  reducaoPendente(i: ItemDecisao): boolean {
    const atual = i.produto?.preco_atual;
    const novo = i.preco_proposto;
    const atualiza = i.decisao === 'ATUALIZAR' || (i.decisao === 'VINCULAR' && i.atualizar_preco);
    return atualiza && atual != null && novo != null && novo < atual && !i.reducao_confirmada;
  }

  // --- N2 ---
  abrirCadastro(i: ItemDecisao): void {
    const c = i.cadastro ?? {};
    this.form.set({
      nome: c.nome ?? i.x_prod,
      categoria_id: c.categoria_id ? String(c.categoria_id) : '',
      unidade_venda: c.unidade_venda ?? i.u_com,
      fator: String(i.fator),
      estoque_minimo: String(c.estoque_minimo ?? this.dados.value()?.estoque_minimo_padrao ?? 0),
      codigo_barras: c.codigo_barras ?? (i.fator === 1 ? (i.c_ean ?? '') : ''),
      restrita_marca: 'AUTO',
    });
    this.erro.set(null);
    this.painel.set({ tipo: 'cadastrar', item: i });
  }

  abrirVinculo(i: ItemDecisao): void {
    this.busca.set('');
    this.escolhido.set(i.vincular_produto_id);
    this.form.update((f) => ({ ...f, fator: String(i.fator) }));
    this.erro.set(null);
    this.painel.set({ tipo: 'vincular', item: i });
  }

  fatorValido(): number | null {
    const f = Number(this.form().fator.replace(',', '.'));
    return isNaN(f) || f <= 0 ? null : f;
  }

  salvarCadastro(i: ItemDecisao): void {
    const f = this.form();
    const fator = this.fatorValido();
    if (!f.nome.trim() || !f.categoria_id) {
      this.erro.set('Nome e categoria são obrigatórios.');
      return;
    }
    if (fator === null) {
      this.erro.set('O fator deve ser maior que zero.');
      return;
    }
    this.escolher(
      i,
      {
        decisao: 'CADASTRAR',
        fator,
        restrita_marca: f.restrita_marca,
        cadastro: {
          nome: f.nome.trim(),
          categoria_id: Number(f.categoria_id),
          unidade_venda: f.unidade_venda.trim() || null,
          estoque_minimo: f.estoque_minimo === '' ? null : Number(f.estoque_minimo.replace(',', '.')),
          codigo_barras: f.codigo_barras.trim() || null,
        },
      },
      () => this.painel.set(null),
    );
  }

  salvarVinculo(i: ItemDecisao): void {
    const fator = this.fatorValido();
    if (!this.escolhido()) {
      this.erro.set('Escolha o produto.');
      return;
    }
    if (fator === null) {
      this.erro.set('O fator deve ser maior que zero.');
      return;
    }
    this.escolher(i, { decisao: 'VINCULAR', vincular_produto_id: this.escolhido(), fator }, () => this.painel.set(null));
  }

  gerarCodigo(): void {
    this.produtos.codigoInterno().subscribe({
      next: (r) => this.campo('codigo_barras', r.codigo_barras),
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  nomeCategoria(p: ProdutoLinha): string {
    return p.categoria?.nome ?? '';
  }

  // --- Estoque (Dec-3) ---
  quantidade(i: ItemDecisao, texto: string): void {
    const q = Number(texto.replace(',', '.'));
    if (isNaN(q) || q <= 0) {
      this.erro.set('A quantidade deve ser maior que zero.');
      return;
    }
    if (q !== i.entrada) this.escolher(i, { estoque: { quantidade: q } });
  }

  // --- Parcelas (Dec-4) ---
  salvarParcela(): void {
    const p = this.novaParcela();
    const valor = p ? paraCentavos(p.valor) : null;
    if (!p || !p.vencimento || !valor || valor <= 0) {
      this.erro.set('Informe o vencimento e um valor maior que zero.');
      return;
    }
    this.executar(this.api.adicionarParcela(this.notaId(), p.vencimento, valor), () => this.novaParcela.set(null));
  }

  removerParcela(id: number): void {
    this.executar(this.api.removerParcela(this.notaId(), id));
  }

  // --- Sua seleção (3.10, N7, Dec-9, Dec-10) ---
  aplicar(): void {
    this.aplicando.set(true);
    this.falhaAplicar.set(null);
    this.api.aplicar(this.notaId()).subscribe({
      next: () => this.router.navigate(['/notas', this.notaId(), 'etiquetas']),
      error: (e) => {
        this.aplicando.set(false);
        this.falhaAplicar.set(mensagemDeErro(e, 'Não foi possível aplicar as alterações. Nada foi aplicado.'));
        this.dados.reload();
      },
    });
  }

  revisarDepois(): void {
    this.executar(this.api.rascunho(this.notaId()), () =>
      this.router.navigate(['/notas'], { state: { aviso: 'Rascunho salvo. A nota continua aguardando aprovação.' } }),
    );
  }

  rejeitar(): void {
    this.ocupado.set(true);
    this.api.rejeitar(this.notaId()).subscribe({
      next: () => this.router.navigate(['/notas']),
      error: (e) => {
        this.ocupado.set(false);
        this.confirmarRejeicao.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
