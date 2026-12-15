#define AppVer GetEnv("APP_VER")
[Setup]
AppId=MOT Studio Render
AppName=MOT Studio Render
AppVersion={#AppVer}
AppVerName=MOT Studio Render {#AppVer}
VersionInfoVersion={#AppVer}.0
VersionInfoProductVersion={#AppVer}.0
UninstallDisplayName=MOT Studio Render {#AppVer}
AppPublisher=MCP Architecture & Interiors
DefaultDirName={autopf}\MOT Studio Render
DefaultGroupName=MOT Studio Render
OutputBaseFilename=MOT_Studio_Render_Setup_{#AppVer}
OutputDir=installer_out
SetupIconFile=mot_logo.ico
WizardStyle=modern
WizardImageFile=wiz_big.bmp
WizardSmallImageFile=wiz_small.bmp
WizardImageBackColor=$0C0D0D
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
PrivilegesRequired=lowest
[Files]
Source: "mot_logo.ico"; DestDir: "{app}"; DestName: "mot-lime-v2.ico"; Flags: ignoreversion
Source: "dist\MOT_Studio_Render\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "engine\core\*"; DestDir: "{app}\engine\core"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{group}\MOT Studio Render"; Filename: "{app}\MOT_Studio_Render.exe"; IconFilename: "{app}\mot-lime-v2.ico"; AppUserModelID: "MOT.Studio.Render"
Name: "{autodesktop}\MOT Studio Render"; Filename: "{app}\MOT_Studio_Render.exe"; IconFilename: "{app}\mot-lime-v2.ico"; AppUserModelID: "MOT.Studio.Render"
[Run]
Filename: "{app}\MOT_Studio_Render.exe"; Parameters: "--after-update"; Flags: nowait postinstall skipifsilent runasoriginaluser
Filename: "{app}\MOT_Studio_Render.exe"; Parameters: "--after-update"; Flags: nowait runasoriginaluser; Check: WizardSilent
[Code]
const
  BGC = $0C0D0D;      { #0d0d0c }
  PANEL = $121415;    { #151412 }
  TXT = $F0EEEC;      { #eceef0 }
  SUB = $A8A09A;      { #9aa0a8 }

procedure ThemeControl(C: TControl);
var
  i: Integer;
begin
  if C is TNewStaticText then
    TNewStaticText(C).Font.Color := TXT
  else if C is TPanel then
    TPanel(C).Color := BGC
  else if C is TNewCheckListBox then
  begin
    TNewCheckListBox(C).Color := PANEL;
    TNewCheckListBox(C).Font.Color := TXT;
  end
  else if C is TRichEditViewer then
  begin
    TRichEditViewer(C).Color := PANEL;
    TRichEditViewer(C).Font.Color := TXT;
  end
  else if C is TNewMemo then
  begin
    TNewMemo(C).Color := PANEL;
    TNewMemo(C).Font.Color := TXT;
  end
  else if C is TEdit then
  begin
    TEdit(C).Color := PANEL;
    TEdit(C).Font.Color := TXT;
  end
  else if C is TNewComboBox then
  begin
    TNewComboBox(C).Color := PANEL;
    TNewComboBox(C).Font.Color := TXT;
  end
  else if C is TNewCheckBox then
    TNewCheckBox(C).Font.Color := TXT
  else if C is TNewRadioButton then
    TNewRadioButton(C).Font.Color := TXT;
  if C is TWinControl then
    for i := 0 to TWinControl(C).ControlCount - 1 do
      ThemeControl(TWinControl(C).Controls[i]);
end;

procedure ThemeAll;
begin
  WizardForm.Color := BGC;
  WizardForm.Font.Color := TXT;
  WizardForm.InnerPage.Color := BGC;
  WizardForm.MainPanel.Color := PANEL;
  WizardForm.PageNameLabel.Font.Color := TXT;
  WizardForm.PageDescriptionLabel.Font.Color := SUB;
  WizardForm.WelcomeLabel1.Font.Color := TXT;
  WizardForm.WelcomeLabel2.Font.Color := SUB;
  WizardForm.FinishedHeadingLabel.Font.Color := TXT;
  WizardForm.FinishedLabel.Font.Color := SUB;
  WizardForm.WelcomePage.Color := BGC;
  WizardForm.FinishedPage.Color := BGC;
  ThemeControl(WizardForm);
end;

procedure InitializeWizard;
var
  V: TNewStaticText;
begin
  WizardForm.Caption := 'MOT Studio Render {#AppVer} - Setup';
  V := TNewStaticText.Create(WizardForm);
  V.Parent := WizardForm;
  V.Caption := 'Version {#AppVer}';
  V.Font.Style := [fsBold];
  V.Left := ScaleX(20);
  V.Top := WizardForm.NextButton.Top + (WizardForm.NextButton.Height - V.Height) div 2;
  V.Font.Color := SUB;
  ThemeAll;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  ThemeAll;
end;
