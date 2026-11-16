import { useState } from "react";
import { Pressable, StyleSheet, TextInput, TextInputProps, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors } from "@/src/theme";

/** Campo de senha com botão de mostrar/ocultar. */
export function PasswordInput({ style, testID, ...rest }: TextInputProps) {
  const [show, setShow] = useState(false);
  return (
    <View style={styles.wrap}>
      <TextInput {...rest} testID={testID} style={[style, styles.input]} secureTextEntry={!show} autoCapitalize="none" autoCorrect={false} />
      <Pressable testID={`${testID}-toggle`} onPress={() => setShow(!show)} style={styles.eye} hitSlop={8}
        accessibilityRole="button" accessibilityLabel={show ? "Ocultar senha" : "Mostrar senha"}>
        <MaterialCommunityIcons name={show ? "eye-off" : "eye"} size={26} color={colors.muted} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { justifyContent: "center" },
  input: { paddingRight: 56 },
  eye: { position: "absolute", right: 4, width: 48, height: 48, alignItems: "center", justifyContent: "center" },
});
