using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

// Minimal, offline 32-bit VST2 host. No editor window and no audio-device output.
class RenderLama {
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern IntPtr LoadLibrary(string path);
    [DllImport("kernel32.dll", CharSet=CharSet.Ansi)]
    static extern IntPtr GetProcAddress(IntPtr module, string name);
    [DllImport("kernel32.dll")]
    static extern bool FreeLibrary(IntPtr module);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate IntPtr Callback(IntPtr effect, int opcode, int index, IntPtr value, IntPtr ptr, float opt);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate IntPtr Entry(Callback callback);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate void Process(IntPtr effect, IntPtr inputs, IntPtr outputs, int count);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate void SetParam(IntPtr effect, int index, float value);
    [StructLayout(LayoutKind.Sequential)]
    struct Effect {
        public int magic;
        public IntPtr dispatcher, process, setParameter, getParameter;
        public int programs, parameters, inputs, outputs, flags;
        public IntPtr reserved1, reserved2;
        public int initialDelay, realQualities, offQualities;
        public float ioRatio;
        public IntPtr obj, user;
        public int uniqueId, version;
        public IntPtr processReplacing, processDoubleReplacing;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst=56)] public byte[] future;
    }
    const int Rate = 44100, Block = 256;
    static Callback host = Host;
    static IntPtr timeInfo = IntPtr.Zero;
    static IntPtr Host(IntPtr effect, int opcode, int index, IntPtr value, IntPtr ptr, float opt) {
        switch(opcode) {
            case 1: return new IntPtr(2400); // host VST version
            case 7: return timeInfo;
            case 16: return new IntPtr(Rate);
            case 17: return new IntPtr(Block);
            case 22: return new IntPtr(4); // offline
            case 32: case 33:
                if (ptr != IntPtr.Zero) {
                    byte[] name = Encoding.ASCII.GetBytes("Delay Orc Offline\0");
                    Marshal.Copy(name,0,ptr,name.Length);
                }
                return new IntPtr(1);
            case 34: return new IntPtr(1);
            case 37:
                string capability = Marshal.PtrToStringAnsi(ptr);
                return new IntPtr(capability == "sendVstEvents" || capability == "sendVstMidiEvent" ? 1 : 0);
            case 42: return new IntPtr(1); // English
            default: return IntPtr.Zero;
        }
    }
    static void Midi(Callback dispatch, IntPtr effect, int status, int data1, int data2) {
        MidiBatch(dispatch,effect,new int[]{status,data1,data2});
    }
    static void MidiBatch(Callback dispatch, IntPtr effect, int[] data) {
        int count=data.Length/3, headerSize=8+Math.Max(2,count)*4;
        IntPtr events=Marshal.AllocHGlobal(headerSize);
        IntPtr[] midi=new IntPtr[count];
        try {
            Marshal.Copy(new byte[headerSize],0,events,headerSize);
            Marshal.WriteInt32(events,0,count);
            for(int i=0;i<count;i++) {
                midi[i]=Marshal.AllocHGlobal(32);
                Marshal.Copy(new byte[32],0,midi[i],32);
                Marshal.WriteInt32(midi[i],0,1);
                Marshal.WriteInt32(midi[i],4,32);
                for(int j=0;j<3;j++) Marshal.WriteByte(midi[i],24+j,(byte)data[i*3+j]);
                Marshal.WriteIntPtr(events,8+i*4,midi[i]);
            }
            dispatch(effect,25,0,IntPtr.Zero,events,0);
        } finally {
            foreach(IntPtr p in midi) if(p!=IntPtr.Zero) Marshal.FreeHGlobal(p);
            Marshal.FreeHGlobal(events);
        }
    }
    static int Main(string[] args) {
        if (args.Length != 7) {
            Console.Error.WriteLine("Usage: RenderLama.exe plugin.dll output.wav note vowel(0..16383) voice(0..127) durationMs velocity");
            return 2;
        }
        IntPtr module = IntPtr.Zero, fx = IntPtr.Zero, outputs = IntPtr.Zero;
        Callback dispatch = null;
        IntPtr[] channels = null;
        try {
            if (IntPtr.Size != 4) throw new Exception("Build this host with /platform:x86.");
            module = LoadLibrary(Path.GetFullPath(args[0]));
            if(module == IntPtr.Zero) throw new Exception("LoadLibrary error " + Marshal.GetLastWin32Error());
            IntPtr entryPtr = GetProcAddress(module,"VSTPluginMain");
            if(entryPtr == IntPtr.Zero) entryPtr = GetProcAddress(module,"main");
            if(entryPtr == IntPtr.Zero) throw new Exception("No VST entry point.");
            timeInfo = Marshal.AllocHGlobal(88);
            Marshal.Copy(new byte[88],0,timeInfo,88);
            Marshal.Copy(new double[]{0, Rate, 0, 0, 120, 0, 0, 0},0,timeInfo,8);
            Entry entry = (Entry)Marshal.GetDelegateForFunctionPointer(entryPtr,typeof(Entry));
            fx = entry(host);
            if(fx == IntPtr.Zero) throw new Exception("Plugin creation failed.");
            Effect e = (Effect)Marshal.PtrToStructure(fx,typeof(Effect));
            if(e.magic != 0x56737450 || e.outputs < 1 || e.outputs > 8) throw new Exception("Invalid VST effect.");
            dispatch = (Callback)Marshal.GetDelegateForFunctionPointer(e.dispatcher,typeof(Callback));
            dispatch(fx,0,0,IntPtr.Zero,IntPtr.Zero,0); // open
            dispatch(fx,10,0,IntPtr.Zero,IntPtr.Zero,Rate);
            dispatch(fx,11,0,new IntPtr(Block),IntPtr.Zero,0);
            Console.WriteLine("VST: " + e.inputs + " in / " + e.outputs + " out; " + e.parameters + " parameters");
            IntPtr name = Marshal.AllocHGlobal(256);
            try {
                for(int i=0;i<e.parameters;i++) {
                    Marshal.Copy(new byte[256],0,name,256);
                    dispatch(fx,8,i,IntPtr.Zero,name,0);
                    Console.WriteLine("Parameter " + i + ": " + Marshal.PtrToStringAnsi(name));
                }
            } finally { Marshal.FreeHGlobal(name); }
            dispatch(fx,12,0,new IntPtr(1),IntPtr.Zero,0); // mains on
            dispatch(fx,71,0,IntPtr.Zero,IntPtr.Zero,0); // start process
            Process process = (Process)Marshal.GetDelegateForFunctionPointer(
                e.processReplacing != IntPtr.Zero ? e.processReplacing : e.process,typeof(Process));
            channels = new IntPtr[e.outputs];
            outputs = Marshal.AllocHGlobal(e.outputs * IntPtr.Size);
            for(int c=0;c<e.outputs;c++) {
                channels[c] = Marshal.AllocHGlobal(Block*4);
                Marshal.WriteIntPtr(outputs,c*IntPtr.Size,channels[c]);
            }
            int note = int.Parse(args[2]), vowel = int.Parse(args[3]), voice = int.Parse(args[4]);
            int duration = int.Parse(args[5]), velocity = int.Parse(args[6]);
            if(note<0 || note>127 || vowel<0 || vowel>16383 || voice<0 || voice>127 ||
                duration<10 || duration>10000 || velocity<1 || velocity>127) throw new Exception("Invalid MIDI/render bounds.");
            // One event batch per audio block: the plugin retains only the latest batch.
            // CC 12 = delay, 5 = glide, 1 = vibrato, 7 = volume, 13 = vocal character.
            int onFrames = (int)(Rate * duration / 1000.0);
            int frames = onFrames + Rate/3;
            int rendered = 0;
            bool off = false;
            float[][] samples = new float[e.outputs][];
            for(int c=0;c<e.outputs;c++) samples[c] = new float[Block];
            MidiBatch(dispatch,fx,new int[]{
                0xB0,12,0, 0xB0,5,0, 0xB0,1,0, 0xB0,7,100,
                0xB0,13,voice, 0xE0,vowel & 127,(vowel >> 7) & 127,
                0x90,note,velocity
            });
            using(BinaryWriter writer = new BinaryWriter(File.Create(args[1]))) {
                int bytes = frames*e.outputs*4;
                writer.Write(Encoding.ASCII.GetBytes("RIFF")); writer.Write(36+bytes);
                writer.Write(Encoding.ASCII.GetBytes("WAVEfmt ")); writer.Write(16);
                writer.Write((short)3); writer.Write((short)e.outputs);
                writer.Write(Rate); writer.Write(Rate*e.outputs*4);
                writer.Write((short)(e.outputs*4)); writer.Write((short)32);
                writer.Write(Encoding.ASCII.GetBytes("data")); writer.Write(bytes);
                while(rendered<frames) {
                    if(!off && rendered>=onFrames) {
                        Midi(dispatch,fx,0x80,note,0); off=true;
                    }
                    int count = Math.Min(Block,frames-rendered);
                    if(!off) count=Math.Min(count,onFrames-rendered);
                    for(int c=0;c<e.outputs;c++) Marshal.Copy(new float[Block],0,channels[c],Block);
                    Marshal.Copy(new double[]{rendered},0,timeInfo,1);
                    process(fx,IntPtr.Zero,outputs,count);
                    for(int c=0;c<e.outputs;c++) Marshal.Copy(channels[c],samples[c],0,count);
                    for(int i=0;i<count;i++) for(int c=0;c<e.outputs;c++) {
                        float sample=samples[c][i];
                        if(float.IsNaN(sample) || float.IsInfinity(sample)) throw new Exception("Non-finite plugin output.");
                        writer.Write(sample);
                    }
                    rendered+=count;
                }
            }
            Console.WriteLine("Rendered " + args[1]);
            return 0;
        } catch(Exception ex) { Console.Error.WriteLine(ex); return 1; }
        finally {
            if(dispatch!=null && fx!=IntPtr.Zero) {
                dispatch(fx,72,0,IntPtr.Zero,IntPtr.Zero,0);
                dispatch(fx,12,0,IntPtr.Zero,IntPtr.Zero,0);
                dispatch(fx,1,0,IntPtr.Zero,IntPtr.Zero,0);
            }
            if(channels!=null) foreach(IntPtr p in channels) if(p!=IntPtr.Zero) Marshal.FreeHGlobal(p);
            if(outputs!=IntPtr.Zero) Marshal.FreeHGlobal(outputs);
            if(timeInfo!=IntPtr.Zero) Marshal.FreeHGlobal(timeInfo);
            if(module!=IntPtr.Zero) FreeLibrary(module);
            GC.KeepAlive(host);
        }
    }
}
