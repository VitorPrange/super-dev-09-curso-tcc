import { DatePipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { API_URL, mensagemDeErro, reais } from '../../core/api';
import { textoDecimal } from '../../core/mascaras';
import { arredondar, paraCentavos } from '../../core/notas';
import { PrecosService, ProdutoLinha } from '../../core/produtos';
import { BuscaProduto } from '../../shared/busca-produto';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { ConfigNav } from './config-nav';

interface Travado { produto_id: number; produto_nome: string; preco: number; travado_em: string }
interface Margem { produto_id: number; produto_nome: string; percentual: number; preco_atual: number; definida_em: string }

/** C2 — Preços. `estado` = aba: undefined (Margem e arredondamento) | 'travados' | 'margens'. */
@Component({
  selector: 'app-cfg-precos',
  imports: [RouterLink, Icon, ConfigNav, DatePipe, BuscaProduto, CampoMascara],
  templateUrl: './precos.html',
  styles: `.link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }`,
})
export class CfgPrecos {
  private readonly http = inject(HttpClient);
  private readonly precosApi = inject(PrecosService);
  protected readonly reais = reais;
  protected readonly textoDecimal = textoDecimal;
  protected readonly round = Math.round;

  readonly estado = input<string>();

  readonly config = rxResource({ stream: () => this.http.get<{ margem_global: number; arredondar_precos: boolean }>(`${API_URL}/config/precos`) });
  readonly travados = rxResource({ stream: () => this.http.get<Travado[]>(`${API_URL}/precos-travados`) });
  readonly margens = rxResource({ stream: () => this.http.get<Margem[]>(`${API_URL}/margens-individuais`) });

  readonly margem = signal('30');
  readonly arredondarLigado = signal(false);
  readonly simulacao = signal('97,50');
  readonly salvando = signal(false);
  readonly mensagem = signal<string | null>(null);
  readonly erro = signal<string | null>(null);
  readonly adicionando = signal(false);
  readonly editandoMargem = signal<Margem | null>(null);
  readonly novaMargemPara = signal<ProdutoLinha | null>(null);
  readonly busca = signal('');

  readonly fator = computed(() => 1 + (Number(this.margem().replace(',', '.')) || 0) / 100);
  readonly sobreVenda = computed(() => Math.round((1 - 1 / this.fator()) * 100));
  readonly simulado = computed(() => {
    const c = paraCentavos(this.simulacao());
    return c == null ? null : arredondar(c);
  });
  readonly travadosFiltrados = computed(() => {
    const q = this.busca().trim().toLowerCase();
    return (this.travados.value() ?? []).filter((t) => !q || t.produto_nome.toLowerCase().includes(q));
  });
  readonly travadosIds = computed(() => new Set((this.travados.value() ?? []).map((t) => t.produto_id)));
  readonly alterado = computed(() => {
    const c = this.config.value();
    return !!c && (Number(this.margem().replace(',', '.')) !== c.margem_global || this.arredondarLigado() !== c.arredondar_precos);
  });

  constructor() {
    effect(() => {
      const c = this.config.value();
      if (c) {
        this.margem.set(textoDecimal(c.margem_global));
        this.arredondarLigado.set(c.arredondar_precos);
      }
    });
  }

  salvar(): void {
    const margem = Number(this.margem().replace(',', '.'));
    if (isNaN(margem) || margem < 0 || margem > 999) return this.erro.set('Margem inválida (0 a 999%).');
    this.salvando.set(true);
    this.erro.set(null);
    this.http.put<{ margem_global: number; arredondar_precos: boolean }>(`${API_URL}/config/precos`, { margem_global: margem, arredondar_precos: this.arredondarLigado() }).subscribe({
      next: (c) => {
        this.salvando.set(false);
        this.config.set(c);
        this.mensagem.set('Salvo. Vale para o preço sugerido nas próximas notas.');
      },
      error: (e) => {
        this.salvando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  travar(p: ProdutoLinha): void {
    this.precosApi.travar(p.id).subscribe({
      next: () => {
        this.adicionando.set(false);
        this.travados.reload();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  destravar(t: Travado): void {
    this.precosApi.destravar(t.produto_id).subscribe({ next: () => this.travados.reload(), error: (e) => this.erro.set(mensagemDeErro(e)) });
  }

  salvarMargem(produtoId: number, texto: string, jaTem: boolean): void {
    const pct = Number(texto.replace(',', '.'));
    if (isNaN(pct) || pct < 0 || pct > 999) return this.erro.set('Margem inválida (0 a 999%).');
    this.precosApi.definirMargem(produtoId, pct, jaTem).subscribe({
      next: () => {
        this.editandoMargem.set(null);
        this.novaMargemPara.set(null);
        this.adicionando.set(false);
        this.erro.set(null);
        this.margens.reload();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  removerMargem(m: Margem): void {
    this.precosApi.removerMargem(m.produto_id).subscribe({ next: () => this.margens.reload(), error: (e) => this.erro.set(mensagemDeErro(e)) });
  }
}
