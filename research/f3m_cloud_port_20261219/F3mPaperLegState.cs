// Disconnected virtual execution only. Real broker authorization/session
// credentials are not part of these DTOs.
internal sealed record F3mPaperLegState(int Version,string NativeStateJson,string? ExternalSnapshotJson,
    long RemoteRevision,long PersistedRevision,long SentRevision,long LocalRevision,bool SaveInFlight,
    bool PendingPrepared,DateTime LastBridgeAck,DateTime SaveDeadline,DateTime OpsSecond,int Ops,
    string Status,string? LocalCheckpointJson);
internal sealed record F3mPaperLegAck(DateTime Due,long Client);
