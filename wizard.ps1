# Окно установки: вопросы, ход установки, вход в Claude и конец - всё в одном окне. Только средства самой Windows: Python ещё не скачан.
# Read-Labels и Say - надписи из labels.txt на нужном языке. Open-Window - окно. Ask-Four - те же вопросы строками, если окно не открылось.
# Саму установку делает install.ps1 в отдельном скрытом процессе: он пишет в install-log.txt, окно читает оттуда, что происходит.
$script:Order = @("ru", "uk", "en", "es", "fr", "de", "it", "pl", "pt")
$script:Own = [ordered]@{ uk = "Українська"; en = "English"; pt = "Português"; es = "Español"; fr = "Français"; de = "Deutsch"; it = "Italiano"; pl = "Polski"; ru = "Русский" }
$script:Labels = New-Object System.Collections.Hashtable      # обычная @{} не отличает «НЕТ» от «Нет»
function Read-Labels {
    foreach ($l in [System.IO.File]::ReadAllLines("$PSScriptRoot\labels.txt", [System.Text.Encoding]::UTF8)) { if ($l -and $l[0] -ne '#') { $p = $l.Split('|'); $script:Labels[$p[0]] = $p } }
}
function Say([string]$key, [string]$lang, $a = @()) {
    $n = [array]::IndexOf($script:Order, $lang); if ($n -lt 0) { $n = 1 }
    $row = $script:Labels[$key]; $t = if ($n -eq 0) { $key } elseif ($row -and $row.Count -gt $n -and $row[$n]) { $row[$n] } elseif ($row) { $row[1] } else { "..." }
    for ($i = 0; $i -lt @($a).Count; $i++) { $t = $t.Replace("{$i}", [string]@($a)[$i]) }
    $t
}
function Stop-Mine {
    # Выключить программу, запущенную из этой папки: по пути к файлу, чужое не трогаем
    $d = "$PSScriptRoot\"; $mine = { @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessId -ne $PID -and $_.ExecutablePath -and $_.ExecutablePath.StartsWith($d, "OrdinalIgnoreCase") }) }
    for ($i = 0; $i -lt 5; $i++) { $p = & $mine; if (-not $p.Count) { return }; $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Start-Sleep -Milliseconds 500 }
}
function Own-Name([string]$l) { if ($l -eq "uk") { "Відгукнись" } else { "Vidguknys" } }      # украинцам по-украински, остальным латиницей
function Windows-Lang { $l = (Get-UICulture).TwoLetterISOLanguageName; if ($script:Own.Contains($l)) { $l } else { "uk" } }
function Has-Claude { [bool]((Get-Command claude -ErrorAction SilentlyContinue) -or (Test-Path "$env:USERPROFILE\.local\bin\claude.exe")) }
function Claude-Path { $c = Get-Command claude -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1; if ($c) { $c.Source } else { "$env:USERPROFILE\.local\bin\claude.exe" } }
function Admin-Ready {
    # Помощник уже стоит для этой папки и той же версии: второй раз Windows не беспокоим
    $box = "$env:ProgramFiles\Otzovis"
    (Test-Path "$box\OtzovisAdmin.exe") -and (Test-Path "$box\home.txt") -and (Get-Content "$box\home.txt" -Raw -Encoding UTF8).Trim() -eq $PSScriptRoot -and (Get-FileHash "$box\helper.cs").Hash -eq (Get-FileHash "$PSScriptRoot\admin\helper.cs").Hash
}
function Past { try { Get-Content "$PSScriptRoot\me.json" -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json } catch { $null } }      # что человек выбрал в прошлый раз
function In-Bubble {
    # Приложение Claude (и другие из Microsoft Store) держит для своих команд личную копию реестра: автозапуск, записанный оттуда, Windows не видит. Пишем пробный ключ и спрашиваем о нём саму Windows
    $n = "Vidguknys-" + [guid]::NewGuid().ToString("N"); $k = "HKCU:\Software\$n"
    try {
        [void](New-Item $k -ErrorAction Stop); $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $r = Invoke-CimMethod -Namespace root/cimv2 -ClassName StdRegProv -MethodName EnumKey -Arguments @{ hDefKey = [uint32]2147483651; sSubKeyName = "$sid\Software" } -ErrorAction Stop
        $r.ReturnValue -eq 0 -and $r.sNames -notcontains $n
    } catch { $false } finally { Remove-Item $k -Recurse -Force -ErrorAction SilentlyContinue }
}
function Run-Outside([string]$line) {
    # Та же установка, но процесс создаёт сама Windows: он уже снаружи. Показываем, что он пишет, и возвращаем его код
    $log = "$PSScriptRoot\install-log.txt"; Remove-Item -LiteralPath $log -Force -ErrorAction SilentlyContinue; $hid = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
    $r = Invoke-CimMethod Win32_Process Create -Arguments @{ CommandLine = "cmd.exe /d /s /c `"powershell -NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\install.ps1`" $line > `"$log`" 2> `"$PSScriptRoot\install-errors.txt`"`""; CurrentDirectory = $PSScriptRoot; ProcessStartupInformation = $hid }
    if ($r.ReturnValue -ne 0) { return $null }; $p = Get-Process -Id $r.ProcessId -ErrorAction SilentlyContinue; if (-not $p) { return $null }; [void]$p.Handle; $said = 0
    do { $end = $p.WaitForExit(1000); $t = Read-Log; if ($t.Length -gt $said) { [Console]::Write($t.Substring($said)); $said = $t.Length } } until ($end); $p.ExitCode
}
function Start-Admin { Start-Process powershell -Verb RunAs -PassThru -WindowStyle Hidden -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\admin\install.ps1`" -User `"$env:USERDOMAIN\$env:USERNAME`"" }
$script:Xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" Width="740" Height="660" WindowStartupLocation="CenterScreen" ResizeMode="CanMinimize"
        Background="#1D1738" Foreground="#FFFFFF" FontSize="15" UseLayoutRounding="True" SnapsToDevicePixels="True">
  <Window.TaskbarItemInfo><TaskbarItemInfo/></Window.TaskbarItemInfo>
  <Window.Resources>
    <Style x:Key="Focus"><Setter Property="Control.Template"><Setter.Value><ControlTemplate><Rectangle Margin="-4" Stroke="#F5F2FC" StrokeThickness="2" RadiusX="14" RadiusY="14"/></ControlTemplate></Setter.Value></Setter></Style>
    <Style TargetType="ScrollBar"><Setter Property="Width" Value="6"/><Setter Property="MinWidth" Value="6"/><Setter Property="Template"><Setter.Value><ControlTemplate TargetType="ScrollBar"><Track x:Name="PART_Track" IsDirectionReversed="True"><Track.Thumb><Thumb><Thumb.Template><ControlTemplate TargetType="Thumb"><Border CornerRadius="3" Background="#5A4E8C"/></ControlTemplate></Thumb.Template></Thumb></Track.Thumb></Track></ControlTemplate></Setter.Value></Setter></Style>
    <Style x:Key="Main" TargetType="Button">
      <Setter Property="FocusVisualStyle" Value="{StaticResource Focus}"/><Setter Property="Foreground" Value="#FFFFFF"/><Setter Property="FontSize" Value="17"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Height" Value="46"/><Setter Property="MinWidth" Value="150"/><Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button">
        <Border x:Name="b" CornerRadius="12" Background="#C92F68" Padding="24,0" RenderTransformOrigin="0.5,0.5"><ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/></Border>
        <ControlTemplate.Triggers><Trigger Property="IsMouseOver" Value="True"><Setter TargetName="b" Property="Background" Value="#D6397A"/></Trigger><Trigger Property="IsPressed" Value="True"><Setter TargetName="b" Property="Background" Value="#B4265B"/><Setter TargetName="b" Property="RenderTransform"><Setter.Value><ScaleTransform ScaleX="0.98" ScaleY="0.98"/></Setter.Value></Setter></Trigger><Trigger Property="IsEnabled" Value="False"><Setter TargetName="b" Property="Background" Value="#3A3062"/><Setter Property="Foreground" Value="#B9B1DC"/></Trigger></ControlTemplate.Triggers>
      </ControlTemplate></Setter.Value></Setter>
    </Style>
    <Style x:Key="Quiet" TargetType="Button">
      <Setter Property="FocusVisualStyle" Value="{StaticResource Focus}"/><Setter Property="Foreground" Value="#CBBFF8"/><Setter Property="FontSize" Value="16"/><Setter Property="Height" Value="46"/><Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button">
        <Border x:Name="b" CornerRadius="12" Background="Transparent" Padding="14,0"><ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/></Border>
        <ControlTemplate.Triggers><Trigger Property="IsMouseOver" Value="True"><Setter TargetName="b" Property="Background" Value="#2B2254"/></Trigger><Trigger Property="IsPressed" Value="True"><Setter TargetName="b" Property="Background" Value="#352B63"/></Trigger></ControlTemplate.Triggers>
      </ControlTemplate></Setter.Value></Setter>
    </Style>
    <Style x:Key="Link" TargetType="Button">
      <Setter Property="FocusVisualStyle" Value="{StaticResource Focus}"/><Setter Property="Foreground" Value="#CBBFF8"/><Setter Property="FontSize" Value="14"/><Setter Property="Cursor" Value="Hand"/><Setter Property="HorizontalAlignment" Value="Left"/>
      <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button"><Border Background="Transparent" Padding="0,5"><TextBlock x:Name="t" Text="{TemplateBinding Content}" TextWrapping="Wrap"/></Border>
        <ControlTemplate.Triggers><Trigger Property="IsMouseOver" Value="True"><Setter TargetName="t" Property="TextDecorations" Value="Underline"/></Trigger></ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter>
    </Style>
    <Style x:Key="One" TargetType="RadioButton">
      <Setter Property="FocusVisualStyle" Value="{StaticResource Focus}"/><Setter Property="Foreground" Value="#F5F2FC"/><Setter Property="FontSize" Value="17"/><Setter Property="Height" Value="54"/><Setter Property="Margin" Value="5"/><Setter Property="Cursor" Value="Hand"/><Setter Property="GroupName" Value="lang"/>
      <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="RadioButton">
        <Border x:Name="b" CornerRadius="12" Background="#272049" Padding="16,0"><Grid><ContentPresenter VerticalAlignment="Center"/><Ellipse x:Name="d" Width="10" Height="10" Fill="#F7BDD2" HorizontalAlignment="Right" Visibility="Collapsed"/></Grid></Border>
        <ControlTemplate.Triggers><Trigger Property="IsMouseOver" Value="True"><Setter TargetName="b" Property="Background" Value="#33295D"/></Trigger><Trigger Property="IsChecked" Value="True"><Setter TargetName="b" Property="Background" Value="#4A2352"/><Setter TargetName="d" Property="Visibility" Value="Visible"/><Setter Property="Foreground" Value="#FFFFFF"/><Setter Property="FontWeight" Value="SemiBold"/></Trigger></ControlTemplate.Triggers>
      </ControlTemplate></Setter.Value></Setter>
    </Style>
    <Style x:Key="Many" TargetType="CheckBox">
      <Setter Property="FocusVisualStyle" Value="{StaticResource Focus}"/><Setter Property="Foreground" Value="#F5F2FC"/><Setter Property="FontSize" Value="17"/><Setter Property="Height" Value="54"/><Setter Property="Margin" Value="5"/><Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="CheckBox">
        <Border x:Name="b" CornerRadius="12" Background="#272049" Padding="16,0"><Grid><ContentPresenter VerticalAlignment="Center"/><Border x:Name="k" Width="20" Height="20" CornerRadius="6" BorderBrush="#7D70B5" BorderThickness="1.5" HorizontalAlignment="Right"><Path x:Name="v" Data="M4,9 L7.5,12.5 L13.5,5.5" Stroke="#1D1738" StrokeThickness="2.2" StrokeStartLineCap="Round" StrokeEndLineCap="Round" StrokeLineJoin="Round" Visibility="Collapsed"/></Border></Grid></Border>
        <ControlTemplate.Triggers><Trigger Property="IsMouseOver" Value="True"><Setter TargetName="b" Property="Background" Value="#33295D"/></Trigger><Trigger Property="IsChecked" Value="True"><Setter TargetName="b" Property="Background" Value="#4A2352"/><Setter TargetName="k" Property="Background" Value="#F7BDD2"/><Setter TargetName="k" Property="BorderBrush" Value="#F7BDD2"/><Setter TargetName="v" Property="Visibility" Value="Visible"/></Trigger></ControlTemplate.Triggers>
      </ControlTemplate></Setter.Value></Setter>
    </Style>
    <Style x:Key="Switch" TargetType="CheckBox">
      <Setter Property="FocusVisualStyle" Value="{StaticResource Focus}"/><Setter Property="Cursor" Value="Hand"/><Setter Property="Foreground" Value="#FFFFFF"/>
      <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="CheckBox">
        <DockPanel Background="Transparent"><Border DockPanel.Dock="Right" x:Name="b" Width="46" Height="26" CornerRadius="13" Background="#3A3062" Margin="24,2,0,0" VerticalAlignment="Top"><Ellipse x:Name="d" Width="18" Height="18" Fill="#B9B1DC" HorizontalAlignment="Left" Margin="4,0"/></Border><ContentPresenter/></DockPanel>
        <ControlTemplate.Triggers><Trigger Property="IsChecked" Value="True"><Setter TargetName="b" Property="Background" Value="#C92F68"/><Setter TargetName="d" Property="HorizontalAlignment" Value="Right"/><Setter TargetName="d" Property="Fill" Value="#FFFFFF"/></Trigger></ControlTemplate.Triggers>
      </ControlTemplate></Setter.Value></Setter>
    </Style>
  </Window.Resources>
  <Grid Margin="40,30,40,26">
    <Grid.RowDefinitions><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions>
    <Grid x:Name="Body"><Grid.RenderTransform><TranslateTransform/></Grid.RenderTransform>
      <DockPanel x:Name="Ask">
        <StackPanel DockPanel.Dock="Top" Orientation="Horizontal"><Image x:Name="Small" Width="40" Height="40" Margin="0,0,12,0"/><TextBlock x:Name="Name" FontSize="17" FontWeight="SemiBold" VerticalAlignment="Center"/></StackPanel>
        <TextBlock x:Name="Title" DockPanel.Dock="Top" FontSize="27" FontWeight="SemiBold" TextWrapping="Wrap" Margin="0,22,0,4"/>
        <TextBlock x:Name="Info" DockPanel.Dock="Top" Foreground="#C8C0E6" FontSize="16" TextWrapping="Wrap"/>
        <ScrollViewer VerticalScrollBarVisibility="Auto" Focusable="False" Margin="0,14,0,0"><StackPanel><UniformGrid x:Name="Tiles" Columns="3" Margin="-5,0" VerticalAlignment="Top"/><StackPanel x:Name="Rows"/></StackPanel></ScrollViewer>
      </DockPanel>
      <StackPanel x:Name="Work" VerticalAlignment="Center" Visibility="Collapsed">
        <Grid Width="132" Height="132"><Image x:Name="Orb"/><Image x:Name="Swirl" RenderTransformOrigin="0.5,0.5"><Image.RenderTransform><RotateTransform/></Image.RenderTransform><Image.OpacityMask><RadialGradientBrush><GradientStop Color="#FF000000" Offset="0.5"/><GradientStop Color="#00000000" Offset="0.8"/></RadialGradientBrush></Image.OpacityMask></Image></Grid>
        <TextBlock x:Name="Head" FontSize="27" FontWeight="SemiBold" TextWrapping="Wrap" TextAlignment="Center" Margin="0,24,0,0"/>
        <TextBlock x:Name="Text" Foreground="#C8C0E6" FontSize="16" LineHeight="23" TextWrapping="Wrap" TextAlignment="Center" MaxWidth="520" Margin="0,8,0,0"/>
        <StackPanel x:Name="Progress" Width="460" Margin="0,26,0,0">
          <Border Height="8" CornerRadius="4" Background="#33295D"><Border x:Name="Bar" CornerRadius="4" Background="#CBBFF8" HorizontalAlignment="Left" Width="8"/></Border>
          <DockPanel Margin="0,9,0,0"><TextBlock x:Name="Percent" DockPanel.Dock="Right" FontSize="15" FontWeight="SemiBold"/><TextBlock x:Name="Bytes" Foreground="#C8C0E6" FontSize="15"/></DockPanel>
        </StackPanel>
        <TextBlock x:Name="Notes" Foreground="#F7BDD2" FontSize="15" TextWrapping="Wrap" TextAlignment="Center" MaxWidth="560" Margin="0,16,0,0"/>
        <Button x:Name="Help" Style="{StaticResource Link}" HorizontalAlignment="Center" Margin="0,12,0,0"/>
      </StackPanel>
    </Grid>
    <DockPanel Grid.Row="1" Margin="0,18,0,0" MinHeight="46" LastChildFill="True">
      <Button x:Name="Next" DockPanel.Dock="Right" Style="{StaticResource Main}" Margin="16,0,0,0"/><Button x:Name="Back" DockPanel.Dock="Left" Style="{StaticResource Quiet}" Margin="-14,0,12,0"/>
      <TextBlock x:Name="Foot" Foreground="#C8C0E6" FontSize="14" TextWrapping="Wrap" VerticalAlignment="Center"/>
    </DockPanel>
  </Grid>
</Window>
'@
function Native {
    # Тёмный заголовок окна и свой значок на панели задач. Не вышло - окно просто останется с обычным заголовком
    try {
        Add-Type -Namespace Vidguk -Name Win -MemberDefinition '[DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int s); [DllImport("shell32.dll", CharSet = CharSet.Unicode)] public static extern int SetCurrentProcessExplicitAppUserModelID(string id);'
        [void][Vidguk.Win]::SetCurrentProcessExplicitAppUserModelID("Vidguknys.Setup"); $script:Dark = $true
    } catch { $script:Dark = $false }
}
function New-Wizard([string]$first) {
    Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase; Native
    $w = [System.Windows.Markup.XamlReader]::Parse($script:Xaml); $script:W = @{ Window = $w; Page = ""; Run = $null; Clock = $null; Extra = @() }
    foreach ($n in "Body", "Ask", "Small", "Name", "Title", "Info", "Tiles", "Rows", "Work", "Orb", "Swirl", "Head", "Text", "Progress", "Bar", "Percent", "Bytes", "Notes", "Help", "Next", "Back", "Foot") { $script:W[$n] = $w.FindName($n) }
    $w.Height = [math]::Min([double]660, [System.Windows.SystemParameters]::WorkArea.Height - 16)      # на маленьком экране окно ниже, а настройки прокручиваются
    $ui = New-Object Uri "$PSScriptRoot\ui\"
    try { $w.FontFamily = New-Object System.Windows.Media.FontFamily $ui, "./#Fixel Text, Segoe UI"; $big = New-Object System.Windows.Media.FontFamily $ui, "./#Fixel Display, Segoe UI"; $script:W.Title.FontFamily = $big; $script:W.Head.FontFamily = $big } catch { }
    try { $i = New-Object System.Windows.Media.Imaging.BitmapImage (New-Object Uri "$PSScriptRoot\ui\orb.png"); foreach ($n in "Small", "Orb", "Swirl") { [System.Windows.Media.RenderOptions]::SetBitmapScalingMode($script:W[$n], "HighQuality"); $script:W[$n].Source = $i }; $w.Icon = [System.Windows.Media.Imaging.BitmapFrame]::Create((New-Object Uri "$PSScriptRoot\ui\orb.ico")) } catch { }
    $script:Answer = @{ Lang = $first; Langs = @($first); Autostart = $true; Admin = $false; Share = $false }; $old = Past      # доступ к защищённым программам включает только сам человек
    if ($old) { if ($script:Own.Contains([string]$old.lang)) { $script:Answer.Lang = $old.lang; $script:W.Extra = @($old.langs | Where-Object { $_ -and $_ -ne $old.lang }) }; $script:Answer.Autostart = $old.autostart -ne $false; $script:Answer.Admin = $old.admin -eq $true; $script:Answer.Share = $old.share -eq $true }      # ставят ещё раз: прежний выбор уже стоит
    $w.Add_SourceInitialized({ if ($script:Dark) { $on = 1; try { [void][Vidguk.Win]::DwmSetWindowAttribute((New-Object System.Windows.Interop.WindowInteropHelper $script:W.Window).Handle, 20, [ref]$on, 4) } catch { } } })
    $w.Add_ContentRendered({ $script:W.Window.Topmost = $true; [void]$script:W.Window.Activate(); $script:W.Window.Topmost = $false })
    $w.Add_Closing({ param($s, $e) if ($script:W.Page -eq "work") { if ([System.Windows.MessageBox]::Show($script:W.Window, (Say "Остановить установку? В следующий раз она продолжит с этого места" $script:Answer.Lang), (Own-Name $script:Answer.Lang), "YesNo", "Question", "No") -ne "Yes") { $e.Cancel = $true } else { Stop-Install } } })
    $script:W.Next.Add_Click({ & $script:W.OnNext }); $script:W.Back.Add_Click({ & $script:W.OnBack }); $script:W.Help.Add_Click({ & $script:W.OnHelp })
    $c = $script:W.Clock = New-Object System.Windows.Threading.DispatcherTimer; $c.Interval = [TimeSpan]::FromMilliseconds(500); $c.Add_Tick({ if ($script:W.OnTick) { & $script:W.OnTick } }); $c.Start()
    Page-Lang
}
function Ease($from, $to, [int]$ms) { $a = New-Object System.Windows.Media.Animation.DoubleAnimation $from, $to, ([TimeSpan]::FromMilliseconds($ms)); $a.EasingFunction = New-Object System.Windows.Media.Animation.QuinticEase; $a }
function Page([string]$name, [bool]$work) {
    # Новая страница: всё лишнее спрятать, содержимое мягко появляется. Кнопки всегда на одном месте
    $x = $script:W; $new = $x.Page -ne $name; $x.Page = $name; $x.OnTick = $null; $l = $script:Answer.Lang; $x.Window.Title = $x.Name.Text = Own-Name $l
    $x.Ask.Visibility = if ($work) { "Collapsed" } else { "Visible" }; $x.Work.Visibility = if ($work) { "Visible" } else { "Collapsed" }
    $x.Tiles.Children.Clear(); $x.Rows.Children.Clear(); foreach ($n in "Info", "Progress", "Notes", "Help", "Back") { $x[$n].Visibility = "Collapsed" }
    $x.Orb.Opacity = $x.Swirl.Opacity = 1; $x.Foot.Text = ""; $x.Next.Visibility = "Visible"; $x.Next.IsEnabled = $true; $x.Next.IsDefault = $true
    if ($new -and [System.Windows.SystemParameters]::ClientAreaAnimation) { $x.Body.BeginAnimation([System.Windows.UIElement]::OpacityProperty, (Ease 0 1 220)); $x.Body.RenderTransform.BeginAnimation([System.Windows.Media.TranslateTransform]::YProperty, (Ease 8 0 220)) }
}
function Spin([bool]$on) {
    $r = $script:W.Swirl.RenderTransform; $p = [System.Windows.Media.RotateTransform]::AngleProperty
    if (-not $on -or -not [System.Windows.SystemParameters]::ClientAreaAnimation) { $r.BeginAnimation($p, $null); return }
    $a = New-Object System.Windows.Media.Animation.DoubleAnimation 0, 360, ([TimeSpan]::FromSeconds(14)); $a.RepeatBehavior = [System.Windows.Media.Animation.RepeatBehavior]::Forever; $r.BeginAnimation($p, $a)
}
function Line([string]$name, [string]$text) { $script:W[$name].Text = $text; $script:W[$name].Visibility = if ($text) { "Visible" } else { "Collapsed" } }
function Offer([string]$name, [string]$text, $do) { $b = $script:W[$name]; $b.Content = $text; $b.Visibility = "Visible"; $script:W["On$name"] = $do }

function Page-Lang {
    Page "lang" $false; $x = $script:W; $me = $script:Answer.Lang
    $x.Title.Text = Say "На каком языке тебе удобно говорить и читать?" $me; Offer "Next" (Say "Дальше" $me) { Page-Langs }
    $f = Windows-Lang
    foreach ($k in @($f) + @($script:Own.Keys | Where-Object { $_ -ne $f })) {
        $b = New-Object System.Windows.Controls.RadioButton; $b.Style = $x.Window.FindResource("One"); $b.Content = $script:Own[$k]; $b.Tag = $k; $b.IsChecked = $k -eq $me
        $b.Add_Checked({ $l = $script:Answer.Lang = $this.Tag; $x = $script:W; $x.Window.Title = $x.Name.Text = Own-Name $l; $x.Title.Text = Say "На каком языке тебе удобно говорить и читать?" $l; $x.Next.Content = Say "Дальше" $l }); [void]$x.Tiles.Children.Add($b)
    }
}
function Page-Langs {
    Page "langs" $false; $x = $script:W; $l = $script:Answer.Lang; 
    $x.Title.Text = Say "На каких ещё языках ты говоришь? Отметь" $l; Line "Info" (Say "Можно ничего не отмечать" $l)
    foreach ($k in $script:Own.Keys) { if ($k -ne $l) {
        $b = New-Object System.Windows.Controls.CheckBox; $b.Style = $x.Window.FindResource("Many"); $b.Content = $script:Own[$k]; $b.Tag = $k; $b.IsChecked = $x.Extra -contains $k
        $note = { $script:W.Extra = @($script:W.Tiles.Children | Where-Object { $_.IsChecked } | ForEach-Object { $_.Tag }) }; $b.Add_Checked($note); $b.Add_Unchecked($note); [void]$x.Tiles.Children.Add($b) } }
    Offer "Back" (Say "Назад" $l) { Page-Lang }; Offer "Next" (Say "Дальше" $l) { $script:Answer.Langs = @($script:Answer.Lang) + @($script:W.Extra | Where-Object { $_ -and $_ -ne $script:Answer.Lang }); Page-Settings }
}
function Need-MB { $all = @($script:Answer.Langs) + "en" | Select-Object -Unique; 1130 + 75 * @($all).Count + $(if (@($all | Where-Object { $_ -notin "ru", "en" }).Count) { 660 } else { 0 }) }      # столько места займут модели речи и голоса
function GB([double]$mb) { $t = ($mb / 1024).ToString("0.0", [Globalization.CultureInfo]::InvariantCulture); if ($script:Answer.Lang -eq "en") { $t } else { $t.Replace(".", ",") } }
function Page-Settings {
    Page "settings" $false; $x = $script:W; $l = $script:Answer.Lang; $x.Title.Text = Say "Проверь настройки" $l
    $rows = @(@("Autostart", (Say "Запускать вместе с Windows" $l), (Say "Помощник включится вместе с компьютером и будет ждать, пока ты его позовёшь" $l), ""),
        @("Admin", (Say "Открывать защищённые программы" $l), (Say "Антивирусы и установщики: помощник будет открывать их по твоей просьбе и нажимать в них кнопки. Windows один раз спросит разрешение" $l), (Say "Антивирусы, установщики и некоторые другие программы Windows защищает особо. Согласись один раз, и помощник будет открывать их по твоей просьбе, нажимать в них кнопки и закрывать их, больше об этом не спрашивая. Перед удалением, отправкой, покупкой и опасными действиями всё равно спросит. Командные строки и реестр не трогает. При установке Windows один раз спросит разрешение, нажми «Да». Риск один: вирус, который уже есть на компьютере, мог бы этим доступом воспользоваться. Выключить можно когда угодно, голосом: «выключи доступ администратора»" $l)),
        @("Share", (Say "Помогать автору" $l), (Say "Так помощник станет лучше для всех. Пока спит, он будет сам отправлять автору только слова: что было не так и что помогло. Без имён, переписки, кода, звука и снимков. Выключить можно голосом: «не делись с автором»" $l), ""))
    foreach ($r in $rows) {
        if ($x.Rows.Children.Count) { $d = New-Object System.Windows.Controls.Border; $d.Height = 1; $d.Background = "#352B63"; [void]$x.Rows.Children.Add($d) }
        $b = New-Object System.Windows.Controls.CheckBox; $b.Style = $x.Window.FindResource("Switch"); $b.Tag = $r[0]; $b.IsChecked = $script:Answer[$r[0]]; $b.Margin = "0,16,12,16"; [System.Windows.Automation.AutomationProperties]::SetName($b, $r[1])
        $s = New-Object System.Windows.Controls.StackPanel; $t = New-Object System.Windows.Controls.TextBlock; $t.Text = $r[1]; $t.FontSize = 18; $t.FontWeight = "SemiBold"; $t.TextWrapping = "Wrap"; [void]$s.Children.Add($t)
        $i = New-Object System.Windows.Controls.TextBlock; $i.Text = $r[2]; $i.FontSize = 15; $i.Foreground = "#C8C0E6"; $i.TextWrapping = "Wrap"; $i.Margin = "0,3,0,0"; [void]$s.Children.Add($i)
        if ($r[3]) { $m = New-Object System.Windows.Controls.Button; $m.Style = $x.Window.FindResource("Link"); $m.Content = Say "Подробнее" $l; $m.Tag = @($i, $r[3]); $m.Add_Click({ $this.Tag[0].Text = $this.Tag[1]; $this.Visibility = "Collapsed" }); [void]$s.Children.Add($m) }      # полный текст раскрывается на том же месте
        $b.Content = $s; $b.Add_Checked({ $script:Answer[$this.Tag] = $true }); $b.Add_Unchecked({ $script:Answer[$this.Tag] = $false });      # не Click: клавиатура и программы для незрячих переключают без щелчка
        [void]$x.Rows.Children.Add($b)
    }
    $gb = [math]::Ceiling(((Need-MB) + 500) / 512) / 2; $size = (GB ($gb * 1024)) -replace "[.,]0$", ""; $x.Foot.Text = if (Has-Claude) { Say "Скачаю около {0} ГБ, это 10-30 минут" $l @($size) } else { Say "Скачаю около {0} ГБ, это 10-30 минут. Поставлю и Claude Code: на этом компьютере его нет" $l @($size) }
    Offer "Back" (Say "Назад" $l) { Page-Langs }; Offer "Next" (Say "Установить" $l) { Page-Work }
}

$script:LogFile = "$PSScriptRoot\install-log.txt"
function Read-Log { try { $s = New-Object IO.FileStream($script:LogFile, "Open", "Read", "ReadWrite"); $r = New-Object IO.StreamReader($s, [Text.Encoding]::UTF8); $t = $r.ReadToEnd(); $r.Close(); $t } catch { "" } }
function Start-Install {
    $a = $script:Answer; $line = "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\install.ps1`" -Lang $($a.Lang) -Langs `"$($a.Langs -join ',')`" -FromWindow" + $(if (-not $a.Autostart) { " -NoAutostart" }) + $(if ($a.Admin) { " -Admin" } else { " -NoAdmin" }) + $(if ($a.Share) { " -Share" })
    $p = Start-Process powershell $line -PassThru -WindowStyle Hidden -RedirectStandardOutput $script:LogFile -RedirectStandardError "$PSScriptRoot\install-errors.txt"; [void]$p.Handle; $p
}
function Stop-Install { $p = $script:W.Run; if ($p -and -not $p.HasExited) { & taskkill /T /F /PID $p.Id 2>$null | Out-Null } }
function Models-MB { try { (Get-ChildItem -LiteralPath "$PSScriptRoot\models" -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1MB } catch { 0 } }
function Set-Bar([double]$k) {
    $x = $script:W; $k = [math]::Max([double]$x.Share, [math]::Min([double]1, [double]$k)); $x.Share = $k; $x.Percent.Text = "{0:0}%" -f [math]::Floor($k * 100); $to = [math]::Max(8, 460 * $k)
    if ([math]::Abs($to - [double]$x.BarTo) -gt 0.5) { $x.BarTo = $to; $x.Bar.BeginAnimation([System.Windows.FrameworkElement]::WidthProperty, (Ease $x.Bar.ActualWidth $to 450)) }
    $t = $x.Window.TaskbarItemInfo; $t.ProgressState = "Normal"; $t.ProgressValue = $k
}
function Page-Work {
    Page "work" $true; $x = $script:W; $l = $script:Answer.Lang; $x.Share = 0.0; $x.BarTo = 0.0; $x.Next.Visibility = "Collapsed"; $x.Progress.Visibility = "Visible"; $x.Bytes.Text = ""
    $x.Head.Text = Say "Готовлю программу" $l; Line "Text" (Say "Можешь заниматься своими делами. Это окно можно свернуть, но не закрывай его" $l); Spin $true; $x.Ticks = 0; $x.Goal = Need-MB; $x.Run = Start-Install; Set-Bar 0.01
    $x.OnTick = {
        $x = $script:W; $l = $script:Answer.Lang; $x.Ticks++; $log = Read-Log; $n = -1; foreach ($m in [regex]::Matches($log, "(?m)^\[(\d)/6\]")) { $n = [int]$m.Groups[1].Value }
        $from, $to = @(@(0.01, 0.06), @(0.10, 0.12), @(0.12, 0.28), @(0.28, 0.33), @(0.33, 0.34), @(0.34, 0.92), @(0.92, 0.99))[[math]::Max(0, $n)]; $mine = $log.Contains((Say "Ставлю Claude Code от Anthropic" $l))
        if ($n -ne $x.Was) { $x.Was = $n; $x.Since = $x.Ticks }; $k = 1 - [math]::Exp(-($x.Ticks - $x.Since) / 90.0); $x.Bytes.Text = ""      # сколько осталось, тут неизвестно: полоса идёт всё медленнее и до конца шага не доходит
        if ($n -eq 5) { if ($x.Ticks % 4 -eq 0 -or -not $x.Got) { $x.Got = Models-MB }; $k = [math]::Min([double]1, [double]($x.Got / $x.Goal)); $x.Bytes.Text = Say "{0} из {1} ГБ" $l @((GB ([math]::Min([double]$x.Got, [double]$x.Goal))), (GB $x.Goal)) }
        Set-Bar ($from + ($to - $from) * $k)
        $x.Head.Text = if ($n -ge 6) { Say "Проверяю, что всё работает" $l } elseif ($n -eq 5) { Say "Учусь слышать и говорить" $l } elseif ($n -le 0 -and $mine) { Say "Ставлю Claude Code от Anthropic" $l } else { Say "Готовлю программу" $l }
        if ($x.Run.HasExited) { if ($x.Run.ExitCode -eq 0) { Set-Bar 1; Page-Admin } else { Page-Stop } }
    }
}
function Page-Stop {
    # Установка остановилась: причина словами человека, подробности по ссылке, кнопка продолжает с того же места
    Page "stop" $true; $x = $script:W; $l = $script:Answer.Lang; Spin $false; $x.Orb.Opacity = 0.7; $x.Swirl.Opacity = 0.15; $x.Window.TaskbarItemInfo.ProgressState = "Error"; $x.Head.Text = Say "Установка остановилась" $l
    $mark = (Say "ОСТАНОВИЛОСЬ: {0}" $l @("")).Trim(); $why = @((Read-Log) -split "\r?\n" | Where-Object { $_.StartsWith($mark) }) | Select-Object -Last 1; $why = if ($why) { $why.Substring($mark.Length).Trim() } else { Say "установка прервалась, подробности в install-log.txt" $l }
    Line "Text" ($why.Substring(0, 1).ToUpper() + $why.Substring(1)); $bad = "[" + (Say "НЕТ" $l) + "] "; Line "Notes" ((@((Read-Log) -split "\r?\n" | Where-Object { $_.StartsWith($bad) } | ForEach-Object { $_.Substring($bad.Length) -replace " \([\d.,]+ s\)$", "" }) | Select-Object -First 3) -join "`n")
    Offer "Help" (Say "Подробнее" $l) { Start-Process notepad.exe "`"$($script:LogFile)`"" }; Offer "Next" (Say "Попробовать ещё раз" $l) { Page-Work }
}
function Page-Admin {
    # Разрешение просит само окно, по нажатию: иначе запрос Windows прячется за другими окнами
    $x = $script:W; $l = $script:Answer.Lang; if (-not $script:Answer.Admin -or (Admin-Ready)) { Page-Login; return }
    Page "admin" $true; Spin $false; $x.Window.TaskbarItemInfo.ProgressState = "Paused"; $x.Head.Text = Say "Сейчас Windows спросит разрешение" $l; Line "Text" (Say "Это доступ к защищённым программам, который ты включил в настройках. Нажми «Да» в окне Windows" $l)
    Offer "Back" (Say "Не включать" $l) { Admin-Off; Page-Login }
    Offer "Next" (Say "Продолжить" $l) {
        $x = $script:W; $x.Next.IsEnabled = $false; try { $x.Run = Start-Admin } catch { Admin-Off; Page-Login; return }      # в окне Windows нажали «Нет»
        $x.Back.Visibility = "Collapsed"; Spin $true; $x.OnTick = { if ($script:W.Run.HasExited) { Page-Login } }      # не собрался - останется включённым: программа поставит его сама, когда понадобится
    }
}
function Admin-Off { Start-Process "$PSScriptRoot\venv\Scripts\python.exe" "setup_me.py --admin off" -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -Wait }
function Ask-Login { $script:W.LoginFile = [IO.Path]::GetTempFileName(); $p = Start-Process (Claude-Path) "auth status" -PassThru -WindowStyle Hidden -RedirectStandardOutput $script:W.LoginFile; [void]$p.Handle; $script:W.Look = $p; $script:W.LoginWatch = [Diagnostics.Stopwatch]::StartNew() }
function Logged-In {
    # $null - ещё спрашиваем. Ответ содержит почту, поэтому файл сразу стирается
    $x = $script:W
    try {
        if (-not $x.Look) { Ask-Login }
        if (-not $x.Look.HasExited) {
            if ($x.LoginWatch.Elapsed.TotalSeconds -lt 20) { return $null }
            Clear-Login; return "unknown"
        }
        $r = ([IO.File]::ReadAllText($x.LoginFile) | ConvertFrom-Json).loggedIn
        Clear-Login; if ($r -is [bool]) { return $r }
    } catch { Clear-Login }
    "unknown"
}
function Clear-Login {
    $x = $script:W
    if ($x.Look -and -not $x.Look.HasExited) { try { $x.Look.Kill(); [void]$x.Look.WaitForExit(1000) } catch { } }
    if ($x.LoginFile) { Remove-Item -LiteralPath $x.LoginFile -Force -ErrorAction SilentlyContinue }
    $x.Look = $x.LoginFile = $null
}
function Page-Unknown {
    Page "unknown" $true; $x = $script:W; $l = $script:Answer.Lang; Spin $false; $x.Head.Text = Say "Не удалось проверить вход в Claude" $l; Line "Text" (Say "Простые команды работают и без него" $l)
    Offer "Back" (Say "Позже" $l) { Page-Done }
    Offer "Next" (Say "Попробовать ещё раз" $l) { Page-Login }
}
function Page-Login {
    Page "check" $true; $x = $script:W; $l = $script:Answer.Lang; Spin $true; $x.Head.Text = Say "Проверяю, что всё работает" $l; Line "Text" ""; $x.Next.Visibility = "Collapsed"; $x.Signed = $false
    $x.OnTick = { $r = Logged-In; if ($null -eq $r) { return }; if ($r -is [string]) { Page-Unknown } elseif ($r) { $script:W.Signed = $true; Page-Done } else { Page-Enter } }
}
function Page-Enter {
    Page "login" $true; $x = $script:W; $l = $script:Answer.Lang; Spin $false; $x.Window.TaskbarItemInfo.ProgressState = "Paused"; $x.Head.Text = Say "Осталось войти в Claude" $l; Line "Text" (Say "Откроется браузер. Войди в свой аккаунт, а я сам замечу и продолжу" $l)
    Offer "Back" (Say "Позже" $l) { Page-Done }
    Offer "Next" (Say "Войти" $l) {
        $x = $script:W; $l = $script:Answer.Lang; try { $x.Run = Start-Process (Claude-Path) "auth login" -PassThru -WindowStyle Hidden } catch { }
        $x.Next.IsEnabled = $false; $x.Next.Content = Say "Жду, пока ты войдёшь" $l; Spin $true; $x.Ticks = 0
        Offer "Help" (Say "Не получается? Попробовать по-другому" $l) { try { if ($script:W.Run -and -not $script:W.Run.HasExited) { Stop-Process -Id $script:W.Run.Id -Force }; $script:W.Run = Start-Process (Claude-Path) "auth login" -PassThru } catch { } }
        $x.OnTick = { $x = $script:W; $x.Ticks++; if (-not $x.Look -and $x.Ticks % 6) { return }; $r = Logged-In; if ($r -is [string]) { Page-Unknown } elseif ($r) { $x.Signed = $true; [void]$x.Window.Activate(); Page-Done } }
    }
}
function Page-Done {
    $unknown = $script:W.Page -eq "unknown"; Clear-Login; Page "done" $true; $x = $script:W; $l = $script:Answer.Lang; Spin $true; $x.Window.TaskbarItemInfo.ProgressState = "None"; $x.Head.Text = Say "Всё готово" $l; Line "Text" (Say "Через несколько секунд внизу экрана появится шар. Он сам покажет, как с ним говорить" $l)
    $say = @((Read-Log) -split "\r?\n" | Where-Object { $_.StartsWith("[!] ") } | ForEach-Object { $_.Substring(4) -replace " \([\d.,]+ s\)$", "" }); if ($unknown) { $say += Say "Простые команды работают и без него" $l } elseif (-not $x.Signed) { $say += Say "Пока ты не вошёл в Claude, работают только простые команды" $l }; Line "Notes" ($say -join "`n")
    Offer "Next" (Say "Запустить" $l) { Start-Process "$env:SystemRoot\System32\cmd.exe" "/c `"`"$PSScriptRoot\2-start.bat`"`"" -WorkingDirectory $PSScriptRoot -WindowStyle Hidden; $script:W.Window.Close() }
}
function Open-Window {
    # Вернёт $false, если окно не открылось (нет графики): тогда install.ps1 спросит строками
    try { New-Wizard (Windows-Lang); [void]$script:W.Window.ShowDialog(); Clear-Login; if ($script:W.Clock) { $script:W.Clock.Stop() }; $true } catch { [IO.File]::WriteAllText("$PSScriptRoot\install-errors.txt", "$_ $($_.InvocationInfo.PositionMessage)"); $false }
}
function Ask-Four {
    # Те же вопросы строками, когда окно не открылось. Вернёт ответы; язык не выбран - украинский
    $f = Windows-Lang; $script:Answer = @{ Lang = ""; Langs = @(); Autostart = $true; Admin = (Past).admin -eq $true; Share = $false }; $keys = @($f) + @($script:Own.Keys | Where-Object { $_ -ne $f })
    for ($i = 0; $i -lt $keys.Count; $i++) { Write-Host "  $($i + 1) - $($script:Own[$keys[$i]])" }
    $n = (Read-Host (Say "На каком языке тебе удобно говорить и читать?" $f)) -as [int]; $l = if ($n -ge 1 -and $n -le $keys.Count) { $keys[$n - 1] } else { "uk" }; $script:Answer.Lang = $l; $script:Answer.Langs = @($l)
    $more = Read-Host (Say "На каких ещё языках ты говоришь? Отметь" $l); foreach ($m in $more -split "\D+") { if ($m -and [int]$m -ge 1 -and [int]$m -le $keys.Count) { $script:Answer.Langs += $keys[[int]$m - 1] } }
    foreach ($q in @("Запускать вместе с Windows?", "Autostart"), @("Разрешить открывать защищённые программы?", "Admin"), @("Помогать автору?", "Share")) { $a = Read-Host ((Say $q[0] $l) + " 1 - " + (Say "Да" $l) + ", 2 - " + (Say "Нет" $l)); if ($a -eq "1") { $script:Answer[$q[1]] = $true } elseif ($a -eq "2") { $script:Answer[$q[1]] = $false } }
    if (-not $script:Answer.Lang) { $script:Answer.Lang = "uk" }
    if (-not @($script:Answer.Langs).Count) { $script:Answer.Langs = @($script:Answer.Lang) }
    $script:Answer
}
