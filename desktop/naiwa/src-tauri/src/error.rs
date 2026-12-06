use serde::Serialize;

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Error {
    BadInput,
    AiConfiguration,
    Busy,
    MissingComponent,
    Io,
    Timeout,
    Cancelled,
    Protocol,
    Identity,
    Exited,
    HistoryBusy,
    HistoryFull,
    HistoryCorrupt,
    HistoryVersion,
    HistoryStorage,
    HistoryMissing,
    HistoryConflict,
    UiConfiguration,
    AttachmentConsent,
    AttachmentLimit,
}

impl From<std::io::Error> for Error {
    fn from(err: std::io::Error) -> Self {
        if err.kind() == std::io::ErrorKind::UnexpectedEof {
            Self::Exited
        } else {
            Self::Io
        }
    }
}
