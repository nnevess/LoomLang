//! Loom values: naturals, tuples and cases.
//!
//! A value may be nested millions of levels deep, and one part may be shared by many owners.
//! So nothing here recurses: matching, printing and freeing walk with their own lists.

use crate::nat::Nat;
use std::io::{self, Write};
use std::rc::Rc;

#[derive(Clone)]
pub enum Value {
    Natural(Nat),
    Tuple(Rc<Tuple>),
    Case(Rc<Case>),
}

pub struct Tuple {
    pub fields: Box<[Value]>,
}

pub struct Case {
    /// The number of a `Tag`: the choice together with the case number.
    pub tag: u32,
    pub payload: Value,
}

/// A choice, by number, and one of its cases.
pub struct Tag {
    pub choice: u32,
    /// How the printed form of such a case starts: `name.j(`.
    pub opening: String,
}

impl Value {
    pub fn tuple(fields: Box<[Value]>) -> Value {
        Value::Tuple(Rc::new(Tuple { fields }))
    }

    pub fn case(tag: u32, payload: Value) -> Value {
        Value::Case(Rc::new(Case { tag, payload }))
    }

    pub fn is_empty_tuple(&self) -> bool {
        matches!(self, Value::Tuple(tuple) if tuple.fields.is_empty())
    }

    /// h: the width of a natural, and one for every tuple and every case.
    pub fn contribution(&self) -> u64 {
        match self {
            Value::Natural(number) => number.bits(),
            Value::Tuple(_) | Value::Case(_) => 1,
        }
    }

    /// Prints the full text: ⟨a,b⟩ for a tuple, name.j(payload) for a case.
    pub fn write(&self, out: &mut impl Write, tags: &[Tag]) -> io::Result<()> {
        self.walk(tags, |piece| match piece {
            Piece::Text(text) => out.write_all(text.as_bytes()),
            Piece::Number(number) => out.write_all(number.to_decimal().as_bytes()),
        })
    }

    /// Takes a bound on the length of the full text from `room`, or fails when it does not fit.
    /// Shared parts are printed once per path, so a small value can have an enormous text.
    pub fn fits(&self, room: &mut u64, tags: &[Tag]) -> Result<(), ()> {
        self.walk(tags, |piece| {
            let length = match piece {
                Piece::Text(text) => text.len() as u64,
                Piece::Number(number) => number.decimal_length_bound(),
            };
            *room = room.checked_sub(length).ok_or(())?;
            Ok(())
        })
    }

    fn walk<E>(&self, tags: &[Tag], mut emit: impl FnMut(Piece) -> Result<(), E>) -> Result<(), E> {
        // The parts still to come of every open tuple or case, with the text that closes it.
        let mut open: Vec<(std::slice::Iter<Value>, &str)> = Vec::new();
        let mut value = self;
        loop {
            match value {
                Value::Natural(number) => emit(Piece::Number(number))?,
                Value::Tuple(tuple) => {
                    emit(Piece::Text("⟨"))?;
                    open.push((tuple.fields.iter(), "⟩"));
                }
                Value::Case(case) => {
                    emit(Piece::Text(&tags[case.tag as usize].opening))?;
                    open.push((std::slice::from_ref(&case.payload).iter(), ")"));
                }
            }
            let mut first = matches!(value, Value::Tuple(_) | Value::Case(_));
            value = loop {
                let Some((parts, closing)) = open.last_mut() else { return Ok(()) };
                match parts.next() {
                    Some(part) => {
                        if !first {
                            emit(Piece::Text(","))?;
                        }
                        break part;
                    }
                    None => {
                        emit(Piece::Text(closing))?;
                        open.pop();
                        first = false;
                    }
                }
            };
        }
    }

    fn is_natural(&self) -> bool {
        matches!(self, Value::Natural(_))
    }
}

enum Piece<'a> {
    Text(&'a str),
    Number(&'a Nat),
}

// Rust drops the fields of a tuple one after the other. Two fields can be the same part, and then
// the second drop frees it, although neither field alone is its last holder. So every tuple that
// holds more than naturals leaves its fields to the list in `free`.
impl Drop for Tuple {
    fn drop(&mut self) {
        if !self.fields.iter().all(Value::is_natural) {
            free(std::mem::take(&mut self.fields).into_vec());
        }
    }
}

impl Drop for Case {
    fn drop(&mut self) {
        if !self.payload.is_natural() {
            free(vec![std::mem::replace(&mut self.payload, Value::Natural(Nat::ZERO))]);
        }
    }
}

/// Drops these values and everything that only they hold.
fn free(mut values: Vec<Value>) {
    while let Some(value) = values.pop() {
        match value {
            Value::Natural(_) => {}
            Value::Tuple(tuple) => {
                if let Some(mut tuple) = Rc::into_inner(tuple) {
                    values.append(&mut std::mem::take(&mut tuple.fields).into_vec());
                }
            }
            Value::Case(case) => {
                if let Some(mut case) = Rc::into_inner(case) {
                    values.push(std::mem::replace(&mut case.payload, Value::Natural(Nat::ZERO)));
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tags() -> Vec<Tag> {
        vec![Tag { choice: 0, opening: "a.1(".to_string() }]
    }

    fn natural(x: u64) -> Value {
        Value::Natural(Nat::Small(x))
    }

    fn text(value: &Value) -> String {
        let mut out = Vec::new();
        value.write(&mut out, &tags()).unwrap();
        String::from_utf8(out).unwrap()
    }

    #[test]
    fn a_value_takes_two_words() {
        assert_eq!(std::mem::size_of::<Value>(), 16);
    }

    #[test]
    fn prints_commas_between_fields_only() {
        let empty = Value::tuple(Box::new([]));
        let pair = Value::tuple(Box::new([natural(1), Value::case(0, empty.clone())]));
        let value = Value::tuple(Box::new([empty.clone(), pair.clone(), pair, natural(0)]));
        assert_eq!(text(&empty), "⟨⟩");
        assert_eq!(text(&value), "⟨⟨⟩,⟨1,a.1(⟨⟩)⟩,⟨1,a.1(⟨⟩)⟩,0⟩");
        assert_eq!(text(&Value::case(0, Value::case(0, natural(7)))), "a.1(a.1(7))");
    }

    #[test]
    fn deep_values_print_and_drop() {
        let mut value = natural(5);
        for i in 0..1_000_000 {
            value = match i % 2 {
                0 => Value::case(0, value),
                _ => Value::tuple(Box::new([value, natural(1)])),
            };
        }
        let text = text(&value);
        assert!(text.ends_with(",1⟩") && text.starts_with("⟨a.1(⟨a.1("));
        let mut room = text.len() as u64;
        assert!(value.fits(&mut room, &tags()).is_ok());
        assert!(value.fits(&mut 100, &tags()).is_err());
        drop(value);
    }

    #[test]
    fn deep_values_with_shared_parts_drop() {
        // Every level holds the level below several times, so no single reference is the last.
        let shapes: [fn(Value) -> Value; 4] = [
            |x| Value::tuple(Box::new([x.clone(), x])),
            |x| Value::tuple(Box::new([x.clone(), natural(1), x.clone(), x])),
            |x| Value::case(0, Value::tuple(Box::new([x.clone(), x]))),
            |x| Value::tuple(Box::new([x.clone(), Value::case(0, x)])),
        ];
        for shape in shapes {
            let mut value = natural(5);
            for _ in 0..200_000 {
                value = shape(value);
            }
            let part = value.clone();
            drop(value);
            drop(part);
        }
    }

    #[test]
    fn sharing_does_not_grow_the_measure_without_end() {
        let mut value = natural(5);
        for _ in 0..200 {
            value = Value::tuple(Box::new([value.clone(), value]));
        }
        assert!(value.fits(&mut 1_000_000, &tags()).is_err());
    }
}
