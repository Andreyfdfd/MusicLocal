using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
namespace LocalMusicSetup;
internal sealed class LunarAtmosphere : IDisposable
{
    [DllImport("winmm.dll", CharSet=CharSet.Unicode)]
    private static extern int mciSendString(string command, StringBuilder? result, int length, IntPtr callback);
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Form,LunarAtmosphere> Instances = new();
    private readonly Button button;
    private readonly System.Windows.Forms.Timer timer = new() { Interval = 50 };
    private readonly string alias = "lunar" + Guid.NewGuid().ToString("N");
    private string? path;
    private bool opened, playing, disposed;
    private int volume, target;
    private int Send(string command) => mciSendString(command, null, 0, IntPtr.Zero);
    private LunarAtmosphere(Button button) { this.button=button; timer.Tick += (_,_) => Tick(); }
    internal static void Attach(Form form, FlowLayoutPanel footer)
    {
        using var probe = Assembly.GetExecutingAssembly().GetManifestResourceStream("LocalMusic.Atmosphere.mp3");
        if (probe is null) return;
        var b = new Button { Text="Музыка: выкл.", Width=145, Height=38, FlatStyle=FlatStyle.Flat, ForeColor=Color.FromArgb(255,223,0), BackColor=Color.FromArgb(24,24,28), AccessibleName="Белый шиповник — Complex Numbers" };
        var player = new LunarAtmosphere(b);
        Instances.Add(form,player);
        b.Click += (_,_) => player.Toggle();
        footer.Controls.Add(b);
        form.FormClosed += (_,_) => player.Dispose();
        form.Disposed += (_,_) => player.Dispose();
    }
    internal static void Stop(Form form) { if (Instances.TryGetValue(form,out var p)) p.Dispose(); }
    private void Toggle()
    {
        if(disposed) return;
        try {
            if(playing && target>0) { target=0; button.Text="Музыка: выкл."; return; }
            if(!opened) {
                path=Path.Combine(Path.GetTempPath(),"LunarAtmosphere-"+Guid.NewGuid().ToString("N")+".mp3");
                using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream("LocalMusic.Atmosphere.mp3") ?? throw new IOException())
                using(var output=new FileStream(path,FileMode.CreateNew)) input.CopyTo(output);
                if(Send($"open \"{path}\" type mpegvideo alias {alias}")!=0) throw new IOException();
                opened=true;
            }
            if(!playing) {
                if(Send($"setaudio {alias} volume to 0")!=0 || Send($"play {alias} from 0")!=0) throw new IOException();
                volume=0; playing=true;
            }
            target=200; button.Text="Музыка: вкл."; timer.Start();
        } catch { Dispose(); button.Text="Звук недоступен"; }
    }
    private void Tick()
    {
        if(!playing) return;
        volume += Math.Clamp(target-volume,-20,20);
        if(Send($"setaudio {alias} volume to {volume}")!=0) { Dispose(); return; }
        if(target==0 && volume==0) { Send($"stop {alias}"); playing=false; timer.Stop(); }
        else if(volume==target) {
            var status=new StringBuilder(64);
            if(mciSendString($"status {alias} mode",status,status.Capacity,IntPtr.Zero)!=0 || status.ToString()=="stopped") {
                playing=false; target=0; button.Text="Музыка: выкл."; timer.Stop();
            }
        }
    }
    public void Dispose()
    {
        if(disposed) return; disposed=true; timer.Stop(); timer.Dispose();
        if(opened) { Send($"stop {alias}"); Send($"close {alias}"); }
        if(path!=null) { try { File.Delete(path); } catch {} }
        if(!button.IsDisposed) button.Enabled=false;
    }
}
