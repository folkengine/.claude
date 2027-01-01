pub struct Tide { pub height_mm: i32 }

impl Tide {
    /// True when the water is under half a metre.
    pub fn is_low(&self) -> bool { self.height_mm < 500 }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn low_water() {
        assert!(Tide { height_mm: 499 }.is_low());
        assert!(!Tide { height_mm: 500 }.is_low());
    }
}
