//! Validate nested legacy payloads before converting them to serde_json values.
use serde::de::{DeserializeSeed, Error, MapAccess, SeqAccess, Visitor};
use serde_json::{Map, Value};
use std::fmt;

const MAX_DEPTH: u8 = 8;
const MAX_ITEMS: usize = 256;
const MAX_STRING: usize = 65536;

pub fn deserialize<'de, D>(deserializer: D) -> Result<Map<String, Value>, D::Error>
where
    D: serde::Deserializer<'de>,
{
    deserializer.deserialize_map(Payload(2)).and_then(|value| {
        if let Value::Object(object) = value {
            Ok(object)
        } else {
            Err(D::Error::custom("expected an object"))
        }
    })
}

struct Payload(u8);

impl<'de> DeserializeSeed<'de> for Payload {
    type Value = Value;

    fn deserialize<D: serde::Deserializer<'de>>(self, deserializer: D) -> Result<Value, D::Error> {
        if self.0 > MAX_DEPTH {
            return Err(D::Error::custom("payload is too deep"));
        }
        deserializer.deserialize_any(self)
    }
}

impl<'de> Visitor<'de> for Payload {
    type Value = Value;

    fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("a bounded bridge JSON value")
    }

    fn visit_bool<E: Error>(self, value: bool) -> Result<Value, E> {
        Ok(Value::Bool(value))
    }
    fn visit_unit<E: Error>(self) -> Result<Value, E> {
        Ok(Value::Null)
    }
    fn visit_i64<E: Error>(self, value: i64) -> Result<Value, E> {
        Ok(Value::from(value))
    }
    fn visit_u64<E: Error>(self, value: u64) -> Result<Value, E> {
        i64::try_from(value)
            .map(Value::from)
            .map_err(|_| E::custom("integer out of range"))
    }
    fn visit_f64<E: Error>(self, value: f64) -> Result<Value, E> {
        serde_json::Number::from_f64(value)
            .map(Value::Number)
            .ok_or_else(|| E::custom("non-finite number"))
    }
    fn visit_str<E: Error>(self, value: &str) -> Result<Value, E> {
        if value.encode_utf16().count() > MAX_STRING {
            return Err(E::custom("string is too long"));
        }
        Ok(Value::String(value.to_owned()))
    }
    fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Value, A::Error> {
        let mut items = Map::new();
        while let Some(key) = map.next_key::<String>()? {
            if items.len() >= MAX_ITEMS
                || key.encode_utf16().count() > MAX_STRING
                || items.contains_key(&key)
            {
                return Err(A::Error::custom("invalid object members"));
            }
            items.insert(key, map.next_value_seed(Payload(self.0 + 1))?);
        }
        Ok(Value::Object(items))
    }
    fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Value, A::Error> {
        let mut items = Vec::new();
        while let Some(value) = seq.next_element_seed(Payload(self.0 + 1))? {
            if items.len() >= MAX_ITEMS {
                return Err(A::Error::custom("too many array items"));
            }
            items.push(value);
        }
        Ok(Value::Array(items))
    }
}

#[cfg(test)]
mod tests {
    use std::fmt::Write;

    #[test]
    fn nested_duplicates_out_of_range_integer_and_depth_are_rejected() {
        for body in [
            r#"{"f":{"key":1,"key":2}}"#,
            r#"{"f":9223372036854775808}"#,
            r#"{"f":[[[[[[["蛙"]]]]]]]}"#,
            r#"["not-an-object"]"#,
        ] {
            let mut deserializer = serde_json::Deserializer::from_str(body);
            assert!(super::deserialize(&mut deserializer).is_err(), "{body}");
        }
    }

    #[test]
    fn bounded_object_and_array_remain_compatible() {
        let mut deserializer =
            serde_json::Deserializer::from_str(r#"{"test":[null,true,1,2.5,"奶蛙"]}"#);
        assert_eq!(
            super::deserialize(&mut deserializer).unwrap()["test"][4],
            "奶蛙"
        );
        let mut oversized = String::from("{\"test\":[0");
        for _ in 0..256 {
            write!(oversized, ",0").unwrap();
        }
        oversized.push_str("]}");
        let mut deserializer = serde_json::Deserializer::from_str(&oversized);
        assert!(super::deserialize(&mut deserializer).is_err());
    }
}
