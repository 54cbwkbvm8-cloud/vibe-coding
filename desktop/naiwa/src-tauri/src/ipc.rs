use crate::error::Error;
use serde::{de::DeserializeOwned, Serialize};
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt};

pub async fn read<T: DeserializeOwned>(
    stream: &mut (impl AsyncRead + Unpin),
    limit: usize,
) -> Result<T, Error> {
    let length = stream.read_u32().await? as usize;
    if length == 0 || length > limit {
        return Err(Error::Protocol);
    }
    let mut body = vec![0; length];
    stream.read_exact(&mut body).await?;
    serde_json::from_slice(&body).map_err(|_| Error::Protocol)
}

pub async fn write(
    stream: &mut (impl AsyncWrite + Unpin),
    message: &impl Serialize,
    limit: usize,
) -> Result<(), Error> {
    let body = serde_json::to_vec(message).map_err(|_| Error::Protocol)?;
    if body.is_empty() || body.len() > limit || u32::try_from(body.len()).is_err() {
        return Err(Error::Protocol);
    }
    stream.write_u32(body.len() as u32).await?;
    stream.write_all(&body).await?;
    stream.flush().await?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde::Deserialize;
    use serde_json::{json, Value};

    #[tokio::test]
    async fn unicode_round_trip() {
        let (mut send, mut recv) = tokio::io::duplex(128);
        let value = json!({"text":"奶蛙🐸"});
        write(&mut send, &value, 64).await.unwrap();
        assert_eq!(read::<Value>(&mut recv, 64).await.unwrap(), value);
    }

    #[tokio::test]
    async fn rejects_zero_huge_invalid_json_and_truncation() {
        for raw in [
            &b"\0\0\0\0"[..],
            b"\xff\xff\xff\xff",
            b"\0\0\0\x01\xff",
            b"\0\0\0\x05{}",
        ] {
            let (mut send, mut recv) = tokio::io::duplex(16);
            send.write_all(raw).await.unwrap();
            drop(send);
            assert!(read::<Value>(&mut recv, 8).await.is_err());
        }
    }

    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Strict {
        #[serde(rename = "v")]
        _version: u8,
    }

    #[tokio::test]
    async fn strict_schema_rejects_unknown_and_duplicate_envelope_keys() {
        for raw in [
            b"{\"v\":1,\"v\":1}".as_slice(),
            b"{\"v\":1,\"injected\":true}",
        ] {
            let (mut send, mut recv) = tokio::io::duplex(64);
            send.write_u32(raw.len() as u32).await.unwrap();
            send.write_all(raw).await.unwrap();
            assert!(matches!(
                read::<Strict>(&mut recv, 64).await,
                Err(Error::Protocol)
            ));
        }
    }
}
