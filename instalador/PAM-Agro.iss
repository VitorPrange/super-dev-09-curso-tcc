; Instalador do Pet Agro. Gerado pelo empacotar.ps1:  ISCC /DVersao=1.0.0 PAM-Agro.iss
;
; Como a atualização se protege: a versão que está funcionando é renomeada para programa.anterior e só é apagada
; depois que a nova instala, migra o banco e deixa o arquivo "completo.txt". Se algo falhar no caminho, ela volta.

#ifndef Versao
  #error Passe /DVersao=X.Y.Z
#endif
; As pastas continuam com o nome antigo: instalações que já existem guardam os dados nelas.
#define Dados "{commonappdata}\PAM Agro"

[Setup]
AppId={{6B0E2C0B-6C0E-4B53-9D0B-5B8C3E1F7A42}
AppName=Pet Agro
AppVersion={#Versao}
AppVerName=Pet Agro {#Versao}
AppPublisher=Pet Agro
VersionInfoVersion={#Versao}
DefaultDirName={commonpf64}\PAM Agro
DefaultGroupName=Pet Agro
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
SetupMutex=PAMAgroInstalador,Global\PAMAgroInstalador
AllowCancelDuringInstall=no
CloseApplications=no
RestartIfNeededByRun=no
SetupLogging=yes
WizardStyle=modern
SetupIconFile=..\front-end\public\favicon.ico
UninstallDisplayIcon={app}\programa\PAMAgro.exe
Compression=lzma2/max
SolidCompression=yes
OutputDir=saida
OutputBaseFilename=Instalar-PAM-Agro-{#Versao}

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Dirs]
; Todos os usuários do computador usam o mesmo Pet Agro. O preparo fecha a subpasta mysql só para administradores.
Name: "{#Dados}"; Permissions: users-modify; Flags: uninsneveruninstall

[Files]
Source: "baixados\vc_redist.x64.exe"; Flags: dontcopy
Source: "trabalho\programa\*"; DestDir: "{app}\programa"; Excludes: "\PAMAgro.exe"; Flags: recursesubdirs createallsubdirs ignoreversion
; Por último: enquanto o resto é copiado, um clique no ícone não abre um programa pela metade.
Source: "trabalho\programa\PAMAgro.exe"; DestDir: "{app}\programa"; Flags: ignoreversion

[Icons]
Name: "{commondesktop}\Pet Agro"; Filename: "{app}\programa\PAMAgro.exe"
Name: "{group}\Pet Agro"; Filename: "{app}\programa\PAMAgro.exe"
Name: "{group}\Pet Agro - Suporte"; Filename: "{app}\programa\PAMAgro-Suporte.exe"
Name: "{commonstartup}\Pet Agro"; Filename: "{app}\programa\PAMAgro.exe"; Parameters: "--segundo-plano"

[Run]
Filename: "{app}\programa\PAMAgro.exe"; Description: "Abrir o Pet Agro"; Flags: postinstall nowait skipifsilent runasoriginaluser; Check: Funcionando

[InstallDelete]
; Atalhos de quando o programa se chamava PAM Agro.
Type: files; Name: "{commondesktop}\PAM Agro.lnk"
Type: files; Name: "{commonstartup}\PAM Agro.lnk"
Type: filesandordirs; Name: "{commonprograms}\PAM Agro"

[UninstallRun]
Filename: "{app}\programa\PAMAgro-Suporte.exe"; Parameters: "remover-servico"; Flags: runhidden; RunOnceId: "Servico"

[UninstallDelete]
; Só o programa. Os dados ficam em ProgramData.
Type: filesandordirs; Name: "{app}\programa"
Type: filesandordirs; Name: "{app}\programa.anterior"

[Code]
var
  Programa, Anterior, PastaDados: String;
  Trocando, Falhou, VoltandoVersao: Boolean;

function Executar(const Arquivo, Parametros: String; var Codigo: Integer): Boolean;
begin
  Result := Exec(Arquivo, Parametros, '', SW_HIDE, ewWaitUntilTerminated, Codigo);
  if not Result then Codigo := -1;
  Log(Format('%s %s: %d', [ExtractFileName(Arquivo), Parametros, Codigo]));
end;

function Suporte(const Parametros: String): Integer;
begin
  Executar(Programa + '\PAMAgro-Suporte.exe', Parametros, Result);
end;

function Completa(const Pasta: String): Boolean;
begin
  Result := FileExists(Pasta + '\completo.txt');
end;

function Renomear(const De, Para: String): Boolean;
var
  I: Integer;
begin
  // O antivírus ou o Explorador podem segurar a pasta por alguns segundos.
  for I := 1 to 20 do begin
    Result := RenameFile(De, Para);
    if Result then Exit;
    Sleep(1000);
  end;
end;

procedure Abrir(const Parametros: String);
var
  Codigo: Integer;
begin
  if FileExists(Programa + '\PAMAgro.exe') then
    ExecAsOriginalUser(Programa + '\PAMAgro.exe', Parametros, '', SW_SHOWNORMAL, ewNoWait, Codigo);
end;

procedure Reverter;
begin
  Trocando := False;
  if not DirExists(Anterior) then Exit;  // primeira instalação: não há para onde voltar
  Log('Voltando para a versão anterior');
  Suporte('parar --banco');
  DelTree(Programa, True, True, True);
  if not Renomear(Anterior, Programa) then begin
    Log('Não consegui voltar a pasta');
    Exit;
  end;
  Suporte('preparar --manter-resultado');
  // Uma instalação abortada pode ter levado os atalhos junto.
  CreateShellLink(ExpandConstant('{commondesktop}\Pet Agro.lnk'), '', Programa + '\PAMAgro.exe', '', '', '', 0, SW_SHOWNORMAL);
  CreateShellLink(ExpandConstant('{commonstartup}\Pet Agro.lnk'), '', Programa + '\PAMAgro.exe', '--segundo-plano', '', '', 0, SW_SHOWNORMAL);
end;

function Motivo: String;
var
  Linhas: TArrayOfString;
begin
  Result := '';
  if LoadStringsFromFile(PastaDados + '\logs\resultado.txt', Linhas) and (GetArrayLength(Linhas) > 0) then
    Result := Linhas[0];
end;

function Funcionando: Boolean;
begin
  Result := not Falhou;
end;

function InitializeSetup: Boolean;
var
  Livre, Total: Int64;
begin
  Result := True;
  // Programa novo ao lado do antigo, banco e um backup.
  if GetSpaceOnDisk64(ExpandConstant('{sd}\'), Livre, Total) and (Livre < Int64(2) * 1024 * 1024 * 1024) then begin
    SuppressibleMsgBox('Falta espaço no disco. Libere pelo menos 2 GB e abra o instalador de novo. Nada foi alterado.',
      mbError, MB_OK, IDOK);
    Result := False;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Codigo: Integer;
  Instalada, Nova: Int64;
  Texto: String;
begin
  Result := '';
  Programa := ExpandConstant('{app}\programa');
  Anterior := ExpandConstant('{app}\programa.anterior');
  PastaDados := ExpandConstant('{#Dados}');

  if GetPackedVersion(Programa + '\PAMAgro.exe', Instalada) and Completa(Programa) and StrToVersion('{#Versao}', Nova)
     and (ComparePackedVersion(Nova, Instalada) < 0) then begin
    Texto := VersionToStr(Instalada);
    if SuppressibleMsgBox('Este computador tem a versão ' + Texto + ', mais nova que esta ({#Versao}).' + #13#10#13#10 +
         'Voltar para a versão antiga só funciona restaurando um backup feito nela, e o que foi lançado depois se perde. ' +
         'Quer voltar mesmo assim?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) <> IDYES then begin
      Result := 'Nada foi alterado: este computador já tem uma versão mais nova do Pet Agro.';
      Exit;
    end;
    VoltandoVersao := True;
  end;

  // Exigência do MySQL. Já instalado, mais novo ou pedindo reinício devolvem código diferente de 0 e não são erro:
  // quem confirma que funcionou é o preparo, abrindo o banco.
  ExtractTemporaryFile('vc_redist.x64.exe');
  Executar(ExpandConstant('{tmp}\vc_redist.x64.exe'), '/install /quiet /norestart', Codigo);

  if FileExists(Programa + '\PAMAgro-Suporte.exe') and (Suporte('parar --banco') = 0) then
    Log('Pet Agro desligado')
  else if DirExists(Programa) or DirExists(Anterior) then begin
    // Instalação pela metade ou estragada: desliga pelo Windows.
    Executar(ExpandConstant('{sys}\taskkill.exe'), '/F /IM PAMAgro.exe', Codigo);
    Executar(ExpandConstant('{sys}\net.exe'), 'stop PAMAgroMySQL /y', Codigo);
  end;

  // Sobras de uma instalação que parou no meio (falta de energia).
  if DirExists(Programa) and not Completa(Programa) then begin
    Log('Instalação incompleta encontrada');
    DelTree(Programa, True, True, True);
  end;
  if DirExists(Anterior) then
    if DirExists(Programa) then DelTree(Anterior, True, True, True)
    else Renomear(Anterior, Programa);

  Trocando := True;
  if DirExists(Programa) and not Renomear(Programa, Anterior) then begin
    Trocando := False;
    Suporte('preparar --manter-resultado');
    Abrir('--segundo-plano');
    Result := 'O Windows não deixou trocar os arquivos do Pet Agro: algum programa está usando a pasta. Reinicie o computador e ' +
      'tente de novo. Nada foi alterado.';
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Codigo: Integer;
  Texto: String;
begin
  if CurStep <> ssPostInstall then Exit;
  WizardForm.StatusLabel.Caption := 'Preparando o banco de dados. Pode levar alguns minutos...';
  WizardForm.FilenameLabel.Caption := '';
  WizardForm.ProgressGauge.Style := npbstMarquee;
  Codigo := Suporte('preparar');
  WizardForm.ProgressGauge.Style := npbstNormal;

  if (Codigo = 0) or (VoltandoVersao and (Codigo = 3)) then begin
    SaveStringToFile(Programa + '\completo.txt', '{#Versao}', False);
    Trocando := False;
    DelTree(Anterior, True, True, True);
    if Codigo = 3 then
      MsgBox('Versão {#Versao} instalada. Falta restaurar um backup feito nela: abra "Pet Agro - Suporte" no menu Iniciar ' +
        'e escolha "Restaurar um backup".', mbInformation, MB_OK)
    else if WizardSilent then
      Abrir('--segundo-plano');
    Falhou := Codigo = 3;
    Exit;
  end;

  Falhou := True;
  Texto := Motivo;
  if Texto = '' then Texto := 'O preparo do banco falhou.';
  if DirExists(Anterior) then begin
    Reverter;
    Abrir('--segundo-plano');
    Texto := Texto + #13#10#13#10 + 'O Pet Agro voltou para a versão anterior.';
  end else
    Texto := Texto + #13#10#13#10 + 'Depois de resolver, abra o instalador de novo. Detalhes em ' + PastaDados + '\logs.';
  SuppressibleMsgBox(Texto, mbError, MB_OK, IDOK);
end;

function GetCustomSetupExitCode: Integer;
begin
  Result := 0;
  if Falhou then Result := 20;
end;

procedure DeinitializeSetup;
begin
  // Erro fatal no meio da cópia (disco cheio, arquivo bloqueado): a versão que funcionava volta.
  if Trocando then begin
    Reverter;
    Abrir('--segundo-plano');
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    SuppressibleMsgBox('O Pet Agro foi removido. Os dados da loja e os backups continuam em ' + ExpandConstant('{#Dados}') +
      '. Se instalar de novo, eles voltam.', mbInformation, MB_OK, IDOK);
end;
