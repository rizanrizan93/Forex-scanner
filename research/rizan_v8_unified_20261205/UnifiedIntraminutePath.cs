static class UnifiedIntraminutePath
{
    public static bool LowFirst(ulong minute, ulong seed)
    {
        unchecked
        {
            ulong value = minute + seed + 0x9e3779b97f4a7c15UL;
            value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9UL;
            value = (value ^ (value >> 27)) * 0x94d049bb133111ebUL;
            return ((value ^ (value >> 31)) & 1) == 0;
        }
    }
}
