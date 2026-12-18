import { HttpClient, httpResource } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Observable } from 'rxjs';
import { API_URL, mensagemDeErro } from '../../core/api';
import { Icon } from '../../shared/icon';

interface Resultado {
  criados: number;
  ja_existiam: number;
  ignorados: number;
}

type Acao = 'popular' | 'limpar';

const URL = `${API_URL}/sistema/demonstracao`;

/** Enche o sistema com a planilha de mercadorias (na primeira vez pede o arquivo) ou apaga tudo, menos as contas. */
@Component({
  selector: 'app-popular',
  imports: [Icon, RouterLink],
  template: `
<div class="card p24">
  <h2>Dados de demonstração</h2>
  <p><strong>Popular</strong> cadastra todos os produtos da planilha de mercadorias, com categoria, preço, custo e estoque. O que já existe não muda, então dá para clicar de novo sem duplicar.</p>
  <p><strong>Limpar</strong> apaga produtos, notas, vendas, financeiro, histórico e configurações. Ficam só as contas, com as mesmas senhas.</p>
  @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
  @if (resultado(); as r) {
    <div class="alert ok" role="status"><app-icon name="check-circle" /><span>
      {{ r.criados }} produtos cadastrados. {{ r.ja_existiam }} já existiam. {{ r.ignorados }} linhas ignoradas.
      <a routerLink="/produtos">Ver produtos</a></span></div>
  }
  @if (limpo(); as backup) {
    <div class="alert ok" role="status"><app-icon name="check-circle" /><span>Tudo apagado, menos as contas. O estado de antes ficou no backup {{ backup }}.</span></div>
  }
  @if (ocupado()) { <p class="small mut" role="status">Trabalhando. Pode levar alguns segundos…</p> }
  @if (planilha.hasValue()) {
    @if (confirmando() === 'limpar') {
      <div class="alert err" role="alert"><app-icon name="alert" /><span>Isto apaga <strong>todos os dados da loja</strong> neste computador, menos as contas. Antes, o Pet Agro guarda um backup.</span></div>
      <div class="row g8">
        <button type="button" class="btn danger" (click)="limpar()">Apagar tudo</button>
        <button type="button" class="btn" (click)="confirmando.set(null)">Cancelar</button>
      </div>
    } @else if (confirmando() === 'popular') {
      <div class="alert warn" role="alert"><app-icon name="alert" /><span>Os produtos entram no banco deste computador, junto com os dados que já estão nele. Para tirar depois, só com o Limpar, que apaga tudo.</span></div>
      <div class="row g8">
        <button type="button" class="btn primary" (click)="popular()">Popular agora</button>
        <button type="button" class="btn" (click)="confirmando.set(null)">Cancelar</button>
      </div>
    } @else {
      <div class="row g8">
        @if (planilha.value().tem_planilha) {
          <button type="button" class="btn primary" [disabled]="ocupado()" (click)="pedir()"><app-icon name="package" />Popular</button>
        }
        <label class="btn" [class.primary]="!planilha.value().tem_planilha"><app-icon name="upload" />{{ planilha.value().tem_planilha ? 'Usar outra planilha' : 'Escolher a planilha e popular' }}
          <input #arq type="file" accept=".xlsx" class="sr-only" [disabled]="ocupado()" (change)="pedir(arq.files?.[0]); arq.value = ''" /></label>
        <button type="button" class="btn" [disabled]="ocupado()" (click)="pedir(undefined, 'limpar')"><app-icon name="trash" />Limpar</button>
      </div>
    }
  } @else if (planilha.error()) {
    <div class="alert err" role="alert"><app-icon name="alert" /><span>Não consegui carregar. Recarregue a página.</span></div>
  }
</div>`,
})
export class Popular {
  private readonly http = inject(HttpClient);
  private arquivo: File | undefined;

  protected readonly planilha = httpResource<{ tem_planilha: boolean }>(() => URL);
  protected readonly confirmando = signal<Acao | null>(null);
  protected readonly ocupado = signal(false);
  protected readonly erro = signal<string | null>(null);
  protected readonly resultado = signal<Resultado | null>(null);
  protected readonly limpo = signal<string | null>(null);

  protected pedir(arquivo?: File, acao: Acao = 'popular'): void {
    this.arquivo = arquivo;
    this.erro.set(null);
    this.resultado.set(null);
    this.limpo.set(null);
    this.confirmando.set(acao);
  }

  protected popular(): void {
    const corpo = new FormData();
    if (this.arquivo) corpo.append('arquivo', this.arquivo);
    this.executar(this.http.post<Resultado>(URL, this.arquivo ? corpo : null), (r) => {
      this.resultado.set(r);
      this.planilha.reload();
    });
  }

  protected limpar(): void {
    this.executar(this.http.post<{ backup: string }>(`${API_URL}/sistema/limpar`, null), (r) => this.limpo.set(r.backup));
  }

  private executar<T>(chamada: Observable<T>, sucesso: (r: T) => void): void {
    this.confirmando.set(null);
    this.ocupado.set(true);
    chamada.subscribe({
      next: (r) => {
        this.ocupado.set(false);
        sucesso(r);
      },
      error: (e) => {
        this.ocupado.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
