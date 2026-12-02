import { AuthSplitLayout } from '../components/AuthPrimitives';
import SignInCard from './components/SignInCard';

export default function SignInSide() {
  return (
    <AuthSplitLayout>
      <SignInCard />
    </AuthSplitLayout>
  );
}
